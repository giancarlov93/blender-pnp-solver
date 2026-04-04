"""
operator_joint_ba.py — PNP_OT_JointBA

Bundle Adjustment con GCP come hard constraints.
"""

import bpy
import numpy as np
from bpy.types import Context, MovieClip, Object

from .operator_solve_pose import build_camera_intrinsics, distorsion_coefficients
from .lib_opencv import opencv_matrix_to_blender
from .lib_blender import get_active_clip, get_solve_camera, principal_to_shift
from .lib_ba import (
    IntrinsicsConfig,
    project_points,
    blender_matrix_to_opencv,
    umeyama,
    transform_camera_pose,
    transform_point,
    build_obs_flat,
    build_jac_sparsity,
    ba_residuals,
    reprojection_errors_per_point,
)


# ─────────────────────────────────────────────────────────────────────────────
# Data extraction helpers
# ─────────────────────────────────────────────────────────────────────────────

def _classify_tracks(tracks, points_props):
    """
    Divide i track in GCP (is_gcp=True) e liberi (is_gcp=False).

    Returns
    ───────
    gcp_list  : [(global_idx, track, point_prop), ...]
    free_list : [(global_idx, track, point_prop), ...]
    track_map : {global_idx: ('gcp'|'free', local_idx)}
    gcp_world : np.ndarray (G, 3)   GCP world coordinates (fixed)
    """
    gcp_list, free_list, track_map = [], [], {}

    for gi, (track, pt) in enumerate(zip(tracks, points_props)):
        if pt.is_gcp:
            track_map[gi] = ('gcp', len(gcp_list))
            gcp_list.append((gi, track, pt))
        else:
            track_map[gi] = ('free', len(free_list))
            free_list.append((gi, track, pt))

    gcp_world = (np.array([[pt.X, pt.Y, pt.Z] for _, _, pt in gcp_list], np.float64)
                 if gcp_list else np.zeros((0, 3), np.float64))

    return gcp_list, free_list, track_map, gcp_world


def _collect_observations(tracks, track_map, clip_size):
    """
    Itera tutti i marker di ogni track e raccoglie le osservazioni 2D.

    Returns
    ───────
    frames       : sorted list of frame numbers with any observation
    observations : [(frame_local_idx, 'gcp'|'free', local_point_idx, px, py)]
    """
    w, h = clip_size
    frame_set = set()
    raw = []  # (frame, global_idx, px, py)

    for gi, track in enumerate(tracks):
        if gi not in track_map:
            continue
        for marker in track.markers:
            if marker.mute:
                continue
            # Blender: (0,0)=bottom-left, normalised → OpenCV: (0,0)=top-left, pixels
            px = marker.co[0] * w
            py = h - marker.co[1] * h
            raw.append((marker.frame, gi, px, py))
            frame_set.add(marker.frame)

    frames = sorted(frame_set)
    frame_to_local = {f: i for i, f in enumerate(frames)}

    observations = []
    for f, gi, px, py in raw:
        fi = frame_to_local[f]
        kind, pi = track_map[gi]
        observations.append((fi, kind, pi, px, py))

    return frames, observations


def _gcp_obs_by_frame(frames, observations):
    """Return {frame: [(gcp_local_idx, px, py)]} for GCP-only observations."""
    result = {}
    for fi, kind, pi, px, py in observations:
        if kind == 'gcp':
            result.setdefault(frames[fi], []).append((pi, px, py))
    return result


def _build_bounds(n_params, free_list, pts_offset, params0):
    """
    Costruisce gli array (lb, ub) per scipy.optimize.least_squares.

    Coordinate con lock_x/y/z vengono fissate al valore corrente in params0
    impostando lb[i] == ub[i]. Tutte le altre sono illimitate.
    """
    lb = np.full(n_params, -np.inf)
    ub = np.full(n_params,  np.inf)
    for j, (_, _, pt) in enumerate(free_list):
        base = pts_offset + 3 * j
        for k, attr in enumerate(('lock_x', 'lock_y', 'lock_z')):
            if getattr(pt, attr, False):
                val = float(params0[base + k])
                # TRF richiede lb < ub strettamente; ±1e-9 pinna il parametro
                lb[base + k] = val - 1e-9
                ub[base + k] = val + 1e-9
    return lb, ub


# ─────────────────────────────────────────────────────────────────────────────
# Low-level solvers
# ─────────────────────────────────────────────────────────────────────────────

def _pnp_single_frame(gcp_world, frame_gcp_obs, cmat, dist):
    """
    Esegue solvePnPGeneric su un singolo frame.

    :param frame_gcp_obs: [(gcp_local_idx, px, py)]
    :return: (rvec, tvec) numpy oppure (None, None) se fallisce
    """
    import cv2

    pts3d = np.array([gcp_world[pi] for pi, _, _ in frame_gcp_obs], np.float64)
    pts2d = np.array([[px, py] for _, px, py in frame_gcp_obs], np.float64)

    ok, rvecs, tvecs, _ = cv2.solvePnPGeneric(
        pts3d.reshape(-1, 1, 3),
        pts2d.reshape(-1, 1, 2),
        cmat, dist,
        flags=cv2.SOLVEPNP_SQPNP,
    )
    if not ok or len(rvecs) == 0:
        return None, None
    return rvecs[0].ravel(), tvecs[0].ravel()


def _build_alignment(gcp_list, gcp_world):
    """
    Ricava la similarità  X_world = s * R @ X_recon + t
    dai bundle dei track GCP della ricostruzione Blender.

    Returns (R_align, t_align, s_align) oppure None se non ci sono abbastanza punti.
    """
    src, dst = [], []
    for _, track, pt in gcp_list:
        if track.has_bundle:
            b = track.bundle
            src.append([b.x, b.y, b.z])
            dst.append([pt.X, pt.Y, pt.Z])

    if len(src) < 3:
        return None

    src_np = np.array(src, np.float64)
    dst_np = np.array(dst, np.float64)
    try:
        R, t, s = umeyama(src_np, dst_np)
    except ValueError:
        return None
    return R, t, s


# ─────────────────────────────────────────────────────────────────────────────
# Blender integration helpers
# ─────────────────────────────────────────────────────────────────────────────

def _set_camera_keyframe(cam_obj: Object, scene, frame: int, bl_mat):
    """Imposta matrix_world e inserisce keyframe location+rotation_euler."""
    cam_obj.lock_location = (False, False, False)
    cam_obj.lock_rotation = (False, False, False)
    cam_obj.hide_select = False

    scene.frame_set(frame)
    cam_obj.matrix_world = bl_mat
    cam_obj.keyframe_insert(data_path='location', frame=frame)
    cam_obj.keyframe_insert(data_path='rotation_euler', frame=frame)


def _store_ba_results(cam_obj, scene, movie_clip, frames, params, n_frames,
                      n_free, free_list, gcp_world, obs_flat, intr_cfg, size):
    """
    Scrive i parametri ottimizzati su Blender:
      • keyframe camera per ogni frame
      • X/Y/Z delle track libere
      • intrinseci ottimizzati (se presenti) → tracking camera + camera data
      • ritorna (err_map, avg_err)
    """
    # Camera keyframes
    for fi, f in enumerate(frames):
        rv = params[6 * fi:     6 * fi + 3]
        tv = params[6 * fi + 3: 6 * fi + 6]
        bl_mat = opencv_matrix_to_blender(rv, tv)
        _set_camera_keyframe(cam_obj, scene, f, bl_mat)

    # Free point 3D positions
    n_cam = 6 * n_frames
    if n_free > 0:
        free_3d = params[n_cam: n_cam + 3 * n_free].reshape(n_free, 3)
        for j, (_, _, pt) in enumerate(free_list):
            p = free_3d[j]
            pt.X, pt.Y, pt.Z = float(p[0]), float(p[1]), float(p[2])

    # Intrinseci ottimizzati → scrivi su tracking camera e camera data Blender
    if intr_cfg.any_free:
        cmat_opt, dist_opt = intr_cfg.unpack(params[n_cam + 3 * n_free:])
        tc = movie_clip.tracking.camera
        if intr_cfg.calibrate_f:
            tc.focal_length_pixels = float(cmat_opt[0, 0])
        if intr_cfg.calibrate_cxy:
            tc.principal_point_pixels = (float(cmat_opt[0, 2]),
                                         size[1] - float(cmat_opt[1, 2]))
        if intr_cfg.calibrate_k1:
            tc.brown_k1 = float(dist_opt[0])
        if intr_cfg.calibrate_k2:
            tc.brown_k2 = float(dist_opt[1])
        if intr_cfg.calibrate_k3:
            tc.brown_k3 = float(dist_opt[4])
        # Aggiorna anche la camera Blender (lens, shift)
        camera = cam_obj.data
        camera.lens = tc.focal_length
        shift_x, shift_y = principal_to_shift(tc.principal_point_pixels, size)
        camera.shift_x = shift_x
        camera.shift_y = shift_y

    # Errori per-punto + RMSE globale
    err_map = reprojection_errors_per_point(
        params, n_frames, n_free, obs_flat, intr_cfg)
    res = ba_residuals(params, n_frames, n_free, obs_flat, intr_cfg)
    avg_err = float(np.sqrt(np.mean(res ** 2))) if len(res) > 0 else 0.0

    return err_map, avg_err


# ─────────────────────────────────────────────────────────────────────────────
# Operator
# ─────────────────────────────────────────────────────────────────────────────

class PNP_OT_JointBA(bpy.types.Operator):
    bl_idname = "blender_pnp.joint_ba"
    bl_label = "Joint Bundle Adjustment (GCP)"
    bl_description = (
        "Optimize camera poses and free 3D positions using Bundle Adjustment. "
        "GCPs are fixed hard constraints. "
        "If Blender tracking is available it is used as an initial estimate; "
        "otherwise per-frame PnP is run on frames with manually placed markers."
    )
    bl_options = {'UNDO'}

    def execute(self, context: Context):
        movie_clip: MovieClip = get_active_clip(context)
        if not movie_clip:
            self.report({'WARNING'}, "No MovieClip found.")
            return {'CANCELLED'}

        cam_obj: Object = get_solve_camera(context, movie_clip)
        if not cam_obj:
            self.report({'WARNING'},
                        "No reference camera. "
                        "Select one in the PnP panel of the Clip Editor.")
            return {'CANCELLED'}
        size = movie_clip.size
        tracking_camera = movie_clip.tracking.camera

        cmat = build_camera_intrinsics(tracking_camera, size)
        dist = distorsion_coefficients(tracking_camera)

        tracks      = list(movie_clip.tracking.tracks)
        points_props = list(movie_clip.world_tracking.points)

        if len(tracks) != len(points_props):
            self.report({'WARNING'},
                        "Sync points first with 'Sync PnP Points'.")
            return {'CANCELLED'}

        # ── Classifica track ──────────────────────────────────────────────
        gcp_list, free_list, track_map, gcp_world = _classify_tracks(
            tracks, points_props)

        if len(gcp_list) < 4:
            self.report({'WARNING'},
                        f"At least 4 tracks with is_gcp=True are required "
                        f"(found {len(gcp_list)}).")
            return {'CANCELLED'}

        # ── Raccogli osservazioni ─────────────────────────────────────────
        frames, observations = _collect_observations(tracks, track_map, size)

        if not frames:
            self.report({'WARNING'}, "No active markers found in tracks.")
            return {'CANCELLED'}

        n_frames = len(frames)
        n_free   = len(free_list)

        # ── IntrinsicsConfig dalle flag di calibrazione ───────────────────
        # Costruito qui una volta sola, passato a entrambi i mode
        options = movie_clip.world_tracking.options
        intr_cfg = IntrinsicsConfig(
            cmat, dist,
            calibrate_f   = options.calibrate and options.calibrate_f,
            calibrate_cxy = options.calibrate and options.calibrate_cxy,
            calibrate_k1  = options.calibrate and options.calibrate_k1,
            calibrate_k2  = options.calibrate and options.calibrate_k2,
            calibrate_k3  = options.calibrate and options.calibrate_k3,
        )

        # ── Scegli modalità ───────────────────────────────────────────────
        reconstruction = movie_clip.tracking.reconstruction
        has_tracking = (reconstruction.is_valid
                        and len(list(reconstruction.cameras)) > 0)

        if has_tracking:
            return self._mode_ba(
                context, cam_obj, movie_clip, scene=context.scene,
                gcp_list=gcp_list, free_list=free_list,
                gcp_world=gcp_world, frames=frames, observations=observations,
                n_frames=n_frames, n_free=n_free,
                cmat=cmat, dist=dist, intr_cfg=intr_cfg,
                reconstruction=reconstruction,
            )
        else:
            return self._mode_pnp(
                context, cam_obj, movie_clip, scene=context.scene,
                gcp_list=gcp_list, free_list=free_list,
                gcp_world=gcp_world, frames=frames, observations=observations,
                n_frames=n_frames, n_free=n_free,
                cmat=cmat, dist=dist, intr_cfg=intr_cfg,
            )

    # ─────────────────────────────────────────────────────────────────────
    # Modalità A — Bundle Adjustment (tracking Blender disponibile)
    # ─────────────────────────────────────────────────────────────────────

    def _mode_ba(self, context, cam_obj, movie_clip, scene,
                 gcp_list, free_list, gcp_world, frames, observations,
                 n_frames, n_free, cmat, dist, intr_cfg, reconstruction):

        try:
            from scipy.optimize import least_squares
        except ImportError:
            self.report({'WARNING'},
                        "scipy not available. Falling back to per-frame PnP.")
            return self._mode_pnp(
                context, cam_obj, movie_clip, scene,
                gcp_list, free_list, gcp_world, frames, observations,
                n_frames, n_free, cmat, dist, intr_cfg,
            )

        # ── Allineamento ricostruzione → spazio GCP ───────────────────────
        alignment = _build_alignment(gcp_list, gcp_world)
        if alignment is None:
            self.report({'WARNING'},
                        "At least 3 GCP with reconstructed bundle are required. "
                        "Running per-frame PnP.")
            return self._mode_pnp(
                context, cam_obj, movie_clip, scene,
                gcp_list, free_list, gcp_world, frames, observations,
                n_frames, n_free, cmat, dist, intr_cfg,
            )

        R_align, t_align, s_align = alignment

        # ── Stima iniziale delle pose camera ─────────────────────────────
        recon_by_frame = {rc.frame: rc for rc in reconstruction.cameras}
        gcp_obs_frame  = _gcp_obs_by_frame(frames, observations)

        params0 = np.zeros(6 * n_frames + 3 * n_free + intr_cfg.n_params, np.float64)

        for fi, f in enumerate(frames):
            if f in recon_by_frame:
                # Pose da ricostruzione Blender, trasformata in spazio GCP
                rv_recon, tv_recon = blender_matrix_to_opencv(recon_by_frame[f].matrix)
                rv, tv = transform_camera_pose(rv_recon, tv_recon,
                                               R_align, t_align, s_align)
            elif f in gcp_obs_frame and len(gcp_obs_frame[f]) >= 4:
                # Frame non ricostruito: PnP con i GCP visibili
                rv, tv = _pnp_single_frame(gcp_world, gcp_obs_frame[f], cmat, dist)
                if rv is None:
                    rv, tv = np.zeros(3), np.array([0.0, 0.0, 5.0])
            else:
                # Non abbastanza dati: posa neutra (evita singolarità)
                rv, tv = np.zeros(3), np.array([0.0, 0.0, 5.0])

            params0[6 * fi:     6 * fi + 3] = rv
            params0[6 * fi + 3: 6 * fi + 6] = tv

        # ── Stima iniziale dei punti 3D liberi ───────────────────────────
        offset = 6 * n_frames
        for j, (_, track, pt) in enumerate(free_list):
            if track.has_bundle:
                b = track.bundle
                p_recon = np.array([b.x, b.y, b.z], np.float64)
                p_world = transform_point(p_recon, R_align, t_align, s_align)
            else:
                p_world = np.array([pt.X, pt.Y, pt.Z], np.float64)
            params0[offset + 3 * j: offset + 3 * j + 3] = p_world

        # ── Stima iniziale degli intrinseci (se ottimizzati) ─────────────
        if intr_cfg.any_free:
            params0[6 * n_frames + 3 * n_free:] = intr_cfg.initial_params()

        # ── Bundle Adjustment ─────────────────────────────────────────────
        obs_flat     = build_obs_flat(observations, gcp_world)
        jac_sparsity = build_jac_sparsity(n_frames, n_free, obs_flat, intr_cfg)

        lb, ub = _build_bounds(len(params0), free_list, 6 * n_frames, params0)

        intr_label = f" + intrinsics ({intr_cfg.n_params} param)" if intr_cfg.any_free else ""
        self.report({'INFO'}, f"BA: {n_frames} frames, {len(gcp_list)} GCP, "
                      f"{n_free} free tracks{intr_label}, "
                      f"{len(observations)} observations …")

        # Controllo degenerazione iniziale: evita di avviare il BA se la posa
        # di partenza è completamente sbagliata (Blender si bloccherebbe a lungo)
        res0 = ba_residuals(params0, n_frames, n_free, obs_flat, intr_cfg)
        rms0 = float(np.sqrt(np.mean(res0 ** 2))) if len(res0) > 0 else 0.0
        if rms0 > 5000.0:
            self.report({'WARNING'},
                        f"Errore di riproiezione iniziale troppo alto ({rms0:.0f} px): "
                        "verificare le coordinate GCP e i marker.")
            return {'CANCELLED'}

        result = least_squares(
            ba_residuals,
            params0,
            args=(n_frames, n_free, obs_flat, intr_cfg),
            method='trf',
            bounds=(lb, ub),
            jac_sparsity=jac_sparsity,
            x_scale='jac',
            max_nfev=min(100 * n_frames + 50 * n_free, 2000),
            ftol=1e-4, xtol=1e-4, gtol=1e-4,
        )

        if result.cost > 1e8:
            self.report({'WARNING'},
                        f"BA has a very high cost ({result.cost:.1e}): "
                        "check GCPs and markers.")

        # ── Scrivi risultati in Blender ───────────────────────────────────
        err_map, avg_err = _store_ba_results(
            cam_obj, scene, movie_clip, frames, result.x, n_frames,
            n_free, free_list, gcp_world, obs_flat, intr_cfg, movie_clip.size,
        )

        # Aggiorna errori per-punto in world_tracking.points
        self._store_point_errors(
            movie_clip, gcp_list, free_list, err_map)

        movie_clip.world_tracking.error = avg_err
        self.report({'INFO'},
                f"BA completed in {result.nfev} iterations. "
                f"Mean error: {avg_err:.2f} px")
        return {'FINISHED'}

    # ─────────────────────────────────────────────────────────────────────
    # Modalità B — PnP per-frame (nessun tracking Blender)
    # ─────────────────────────────────────────────────────────────────────

    def _mode_pnp(self, context, cam_obj, movie_clip, scene,
                  gcp_list, free_list, gcp_world, frames, observations,
                  n_frames, n_free, cmat, dist, intr_cfg):
        """
        Inizializza le pose camera con PnP per-frame (usando i GCP),
        poi esegue Bundle Adjustment se scipy è disponibile.
        Funziona anche senza tracking Blender.
        """
        gcp_obs_frame = _gcp_obs_by_frame(frames, observations)

        # ── Step 1: PnP per-frame come stima iniziale ─────────────────────
        init_poses = {}  # frame_local_idx → (rv, tv)
        for fi, f in enumerate(frames):
            obs = gcp_obs_frame.get(f, [])
            if len(obs) < 4:
                continue
            rv, tv = _pnp_single_frame(gcp_world, obs, cmat, dist)
            if rv is not None:
                init_poses[fi] = (rv, tv)

        if not init_poses:
            self.report({'WARNING'},
                        "No frame with ≥4 GCP observations. "
                        "Check that tracks are marked as GCP.")
            return {'CANCELLED'}

        # ── Step 2: BA se scipy disponibile ──────────────────────────────
        try:
            from scipy.optimize import least_squares
            scipy_ok = True
        except ImportError:
            scipy_ok = False

        # Esegui BA se: scipy disponibile E (più frame O intrinseci da calibrare)
        do_ba = scipy_ok and (len(init_poses) > 1 or intr_cfg.any_free)

        if do_ba:
            # Usa solo i frame inizializzati, reindessali
            fi_list   = sorted(init_poses.keys())
            fi_remap  = {fi: new_i for new_i, fi in enumerate(fi_list)}
            n_init    = len(fi_list)
            frames_ba = [frames[fi] for fi in fi_list]

            # Filtra e reindexa le osservazioni
            obs_ba = [(fi_remap[fi], k, pi, px, py)
                      for fi, k, pi, px, py in observations
                      if fi in fi_remap]

            # Costruisci params0
            params0 = np.zeros(6 * n_init + 3 * n_free + intr_cfg.n_params, np.float64)
            for fi, (rv, tv) in init_poses.items():
                ni = fi_remap[fi]
                params0[6 * ni:     6 * ni + 3] = rv
                params0[6 * ni + 3: 6 * ni + 6] = tv
            offset = 6 * n_init
            for j, (_, _, pt) in enumerate(free_list):
                params0[offset + 3 * j: offset + 3 * j + 3] = [pt.X, pt.Y, pt.Z]
            if intr_cfg.any_free:
                params0[offset + 3 * n_free:] = intr_cfg.initial_params()

            obs_flat_ba     = build_obs_flat(obs_ba, gcp_world)
            jac_sparsity_ba = build_jac_sparsity(n_init, n_free, obs_flat_ba, intr_cfg)

            lb_ba, ub_ba = _build_bounds(len(params0), free_list, 6 * n_init, params0)

            intr_label = f" + intrinsics" if intr_cfg.any_free else ""
            self.report({'INFO'}, f"BA (no tracking): {n_init} frames{intr_label}, "
                                  f"{len(obs_ba)} observations …")

            res0 = ba_residuals(params0, n_init, n_free, obs_flat_ba, intr_cfg)
            rms0 = float(np.sqrt(np.mean(res0 ** 2))) if len(res0) > 0 else 0.0
            if rms0 > 5000.0:
                self.report({'WARNING'},
                            f"Errore di riproiezione iniziale troppo alto ({rms0:.0f} px): "
                            "verificare le coordinate GCP e i marker.")
                return {'CANCELLED'}

            result = least_squares(
                ba_residuals,
                params0,
                args=(n_init, n_free, obs_flat_ba, intr_cfg),
                method='trf',
                bounds=(lb_ba, ub_ba),
                jac_sparsity=jac_sparsity_ba,
                x_scale='jac',
                max_nfev=min(100 * n_init + 50 * n_free, 2000),
                ftol=1e-4, xtol=1e-4, gtol=1e-4,
            )

            err_map, avg_err = _store_ba_results(
                cam_obj, scene, movie_clip, frames_ba, result.x, n_init,
                n_free, free_list, gcp_world, obs_flat_ba, intr_cfg, movie_clip.size,
            )
            self._store_point_errors(movie_clip, gcp_list, free_list, err_map)
            movie_clip.world_tracking.error = avg_err
            self.report({'INFO'},
                        f"BA completed. Mean error: {avg_err:.2f} px")
            return {'FINISHED'}

        # ── Fallback: applica i PnP direttamente senza BA ─────────────────
        fixed_cmat, fixed_dist = intr_cfg.fixed()
        total_err = 0.0
        per_point_sq: dict = {}

        for fi, (rv, tv) in init_poses.items():
            f = frames[fi]
            _set_camera_keyframe(cam_obj, scene, f, opencv_matrix_to_blender(rv, tv))
            obs = gcp_obs_frame.get(f, [])
            pts3d     = np.array([gcp_world[pi] for pi, _, _ in obs], np.float64)
            pts2d_obs = np.array([[px, py] for _, px, py in obs], np.float64)
            res2d = project_points(pts3d, rv, tv, fixed_cmat, fixed_dist) - pts2d_obs
            for i, (pi, _, _) in enumerate(obs):
                per_point_sq.setdefault(pi, []).append(float(res2d[i, 0]**2 + res2d[i, 1]**2))
            total_err += float((res2d ** 2).sum())

        n_obs_total = sum(len(v) for v in per_point_sq.values())
        avg_err = float(np.sqrt(total_err / n_obs_total)) if n_obs_total > 0 else 0.0
        movie_clip.world_tracking.error = avg_err
        rms_map = {('gcp', pi): float(np.sqrt(np.mean(sq)))
                   for pi, sq in per_point_sq.items()}
        self._store_point_errors(movie_clip, gcp_list, free_list, rms_map)
        self.report({'INFO'},
                f"PnP on {len(init_poses)}/{n_frames} frames. "
                f"Mean error: {avg_err:.2f} px")
        return {'FINISHED'}

    # ─────────────────────────────────────────────────────────────────────
    # Utility
    # ─────────────────────────────────────────────────────────────────────

    @staticmethod
    def _store_point_errors(movie_clip, gcp_list, free_list, err_map):
        """Scrive gli errori per-punto in world_tracking.points[i].error."""
        pts = movie_clip.world_tracking.points

        for li, (gi, _, _) in enumerate(gcp_list):
            key = ('gcp', li)
            if key in err_map and gi < len(pts):
                pts[gi].error = err_map[key]

        for li, (gi, _, _) in enumerate(free_list):
            key = ('free', li)
            if key in err_map and gi < len(pts):
                pts[gi].error = err_map[key]


def register():
    bpy.utils.register_class(PNP_OT_JointBA)


def unregister():
    bpy.utils.unregister_class(PNP_OT_JointBA)
