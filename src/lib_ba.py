"""
lib_ba.py — Bundle Adjustment math helpers.

No Blender imports here: pure numpy/opencv/scipy so the module
can be tested outside Blender.
"""

import numpy as np


# ─────────────────────────────────────────────────────────────────────────────
# Projection
# ─────────────────────────────────────────────────────────────────────────────

def project_points(pts3d, rvec, tvec, cmat, dist):
    """
    Project (N,3) world points → (N,2) pixel coords via cv2 (usata fuori dal BA).
    """
    import cv2
    p, _ = cv2.projectPoints(
        np.asarray(pts3d, np.float64).reshape(-1, 1, 3),
        np.asarray(rvec, np.float64).reshape(3),
        np.asarray(tvec, np.float64).reshape(3),
        np.asarray(cmat, np.float64),
        np.asarray(dist, np.float64),
    )
    return p.reshape(-1, 2)


def _project_fast(pts3d: np.ndarray, rvec: np.ndarray, tvec: np.ndarray,
                  cmat: np.ndarray, dist: np.ndarray) -> np.ndarray:
    """
    Proiezione vettorizzata pura-numpy (N,3) → (N,2).

    Equivalente a cv2.projectPoints con modello Brown k1,k2,p1,p2,k3.
    Utility autonoma; il BA usa codice analogo inline via _rodrigues_batch.
    """
    import cv2
    R, _ = cv2.Rodrigues(rvec.reshape(3))           # (3,3)
    pts_cam = pts3d @ R.T + tvec.ravel()             # (N,3)
    z  = pts_cam[:, 2]
    x  = pts_cam[:, 0] / z
    y  = pts_cam[:, 1] / z
    k1, k2, p1, p2, k3 = dist[0], dist[1], dist[2], dist[3], dist[4]
    r2 = x*x + y*y;  r4 = r2*r2;  r6 = r4*r2
    rad = 1.0 + k1*r2 + k2*r4 + k3*r6
    xd  = x*rad + 2*p1*x*y + p2*(r2 + 2*x*x)
    yd  = y*rad + p1*(r2 + 2*y*y) + 2*p2*x*y
    fx, fy, cx, cy = cmat[0,0], cmat[1,1], cmat[0,2], cmat[1,2]
    return np.stack([fx*xd + cx, fy*yd + cy], axis=1)


# ─────────────────────────────────────────────────────────────────────────────
# Coordinate-system conversion
# ─────────────────────────────────────────────────────────────────────────────

def blender_matrix_to_opencv(bl_matrix):
    """
    Inverse of lib_opencv.opencv_matrix_to_blender.

    Converts a Blender camera world Matrix (mathutils.Matrix or numpy 4×4)
    to OpenCV (rvec, tvec) in camera space.

    Blender stores:
        bl_matrix = Translation(loc) @ (R_cv2world @ R_bcam2cv).to_4x4()
    where R_bcam2cv = diag(1, -1, -1).

    So:
        rot3x3 = R_cv2world @ R_bcam2cv
        R_cv2world = rot3x3 @ R_bcam2cv.T
        R_cv = R_cv2world.T
        loc = -R_cv2world @ tvec  →  tvec = -R_cv @ loc
    """
    import cv2

    R_bcam2cv = np.array([[1, 0, 0], [0, -1, 0], [0, 0, -1]], np.float64)
    mat = np.array(bl_matrix, np.float64)
    rot3x3 = mat[:3, :3]
    loc = mat[:3, 3]
    R_cv2world = rot3x3 @ R_bcam2cv.T
    R_cv = R_cv2world.T
    tvec = -R_cv @ loc
    rvec, _ = cv2.Rodrigues(R_cv)
    return rvec.ravel(), tvec.ravel()


# ─────────────────────────────────────────────────────────────────────────────
# Similarity alignment  (Umeyama 1991)
# ─────────────────────────────────────────────────────────────────────────────

def umeyama(src, dst):
    """
    Compute a similarity transform (R, t, s) such that  dst ≈ s * R @ src + t.

    :param src: (N,3) source points  (e.g. Blender reconstruction bundles)
    :param dst: (N,3) target points  (e.g. GCP world coordinates)
    :return:    R (3,3), t (3,), s (scalar float)
    :raises:    ValueError if N < 3
    """
    if src.shape[0] < 3:
        raise ValueError("Need at least 3 point correspondences for Umeyama alignment.")

    n = src.shape[0]
    mu_s = src.mean(0)
    mu_d = dst.mean(0)
    s_c = src - mu_s
    d_c = dst - mu_d

    var_s = (s_c ** 2).sum(1).mean()
    if var_s < 1e-12:
        raise ValueError("Source points are degenerate (all the same).")

    H = (d_c.T @ s_c) / n
    U, D, Vt = np.linalg.svd(H)
    S = np.eye(3)
    S[2, 2] = np.sign(np.linalg.det(U @ Vt))  # enforce right-handedness
    R = U @ S @ Vt
    s = float((D * np.diag(S)).sum() / var_s)
    t = mu_d - s * R @ mu_s
    return R, t, s


def transform_camera_pose(rvec, tvec, R_align, t_align, s_align):
    """
    Re-express an OpenCV camera pose from reconstruction space to GCP world space.

    In reconstruction space the camera projects:
        x_cam = R_cam @ X_recon + t_cam

    The alignment is:   X_world = s * R_align @ X_recon + t_align
    Inverting:          X_recon = R_align.T @ (X_world - t_align) / s

    Substituting and scaling by s (projection is scale-invariant):
        s * x_cam = (R_cam @ R_align.T) @ X_world
                    + (s * t_cam  −  R_cam @ R_align.T @ t_align)

    So the new camera pose in world space is:
        R_new = R_cam @ R_align.T
        t_new = s * t_cam  −  R_new @ t_align
    """
    import cv2

    R_cam, _ = cv2.Rodrigues(np.asarray(rvec, np.float64))
    tv = np.asarray(tvec, np.float64).ravel()
    R_new = R_cam @ R_align.T
    t_new = s_align * tv - R_new @ t_align
    rv_new, _ = cv2.Rodrigues(R_new)
    return rv_new.ravel(), t_new.ravel()


def transform_point(pt_recon, R_align, t_align, s_align):
    """Apply similarity transform to a single 3D point."""
    return s_align * R_align @ np.asarray(pt_recon, np.float64) + t_align


# ─────────────────────────────────────────────────────────────────────────────
# Intrinsics configuration (fixed vs. optimised)
# ─────────────────────────────────────────────────────────────────────────────

class IntrinsicsConfig:
    """
    Describes which camera intrinsics are free (optimised by BA) vs. fixed.

    Free parameters are appended at the end of the BA parameter vector:
        [...camera poses..., ...free 3D points..., f?, cx?, cy?, k1?, k2?, k3?]

    Only parameters whose corresponding flag is True are included.
    fx == fy is assumed (square pixels); a single scalar f is used.
    """

    def __init__(self, cmat: np.ndarray, dist: np.ndarray,
                 calibrate_f:   bool = False,
                 calibrate_cxy: bool = False,
                 calibrate_k1:  bool = False,
                 calibrate_k2:  bool = False,
                 calibrate_k3:  bool = False):
        self._cmat = cmat.copy().astype(np.float64)
        self._dist = dist.copy().astype(np.float64)
        self.calibrate_f   = calibrate_f
        self.calibrate_cxy = calibrate_cxy
        self.calibrate_k1  = calibrate_k1
        self.calibrate_k2  = calibrate_k2
        self.calibrate_k3  = calibrate_k3

    @property
    def any_free(self) -> bool:
        return any([self.calibrate_f, self.calibrate_cxy,
                    self.calibrate_k1, self.calibrate_k2, self.calibrate_k3])

    @property
    def n_params(self) -> int:
        return (int(self.calibrate_f)
                + 2 * int(self.calibrate_cxy)
                + int(self.calibrate_k1)
                + int(self.calibrate_k2)
                + int(self.calibrate_k3))

    def initial_params(self) -> np.ndarray:
        """Extract the free intrinsics from the stored cmat/dist as initial values."""
        p = []
        if self.calibrate_f:   p.append(self._cmat[0, 0])
        if self.calibrate_cxy: p += [self._cmat[0, 2], self._cmat[1, 2]]
        if self.calibrate_k1:  p.append(self._dist[0])
        if self.calibrate_k2:  p.append(self._dist[1])
        if self.calibrate_k3:  p.append(self._dist[4])
        return np.array(p, np.float64)

    def unpack(self, intr_params: np.ndarray):
        """
        Reconstruct (cmat, dist) from a slice of the parameter vector.
        Fixed values are taken from the stored baseline.
        """
        cmat = self._cmat.copy()
        dist = self._dist.copy()
        i = 0
        if self.calibrate_f:
            cmat[0, 0] = cmat[1, 1] = intr_params[i]; i += 1
        if self.calibrate_cxy:
            cmat[0, 2] = intr_params[i];     i += 1
            cmat[1, 2] = intr_params[i];     i += 1
        if self.calibrate_k1:
            dist[0] = intr_params[i]; i += 1
        if self.calibrate_k2:
            dist[1] = intr_params[i]; i += 1
        if self.calibrate_k3:
            dist[4] = intr_params[i]; i += 1
        return cmat, dist

    def fixed(self):
        """Return the fixed (cmat, dist) — used when no intrinsics are free."""
        return self._cmat, self._dist


# ─────────────────────────────────────────────────────────────────────────────
# Bundle Adjustment residuals
# ─────────────────────────────────────────────────────────────────────────────

def _rodrigues_batch(rvecs: np.ndarray) -> np.ndarray:
    """Vectorized Rodrigues formula."""
    N      = len(rvecs)
    angles = np.linalg.norm(rvecs, axis=1)
    small  = angles < 1e-10

    axes = rvecs / np.where(small, 1.0, angles)[:, None]

    ca = np.cos(angles)
    sa = np.sin(angles)
    oc = 1.0 - ca

    kx, ky, kz = axes[:, 0], axes[:, 1], axes[:, 2]

    R = np.empty((N, 3, 3), np.float64)
    R[:, 0, 0] = ca + oc * kx * kx
    R[:, 0, 1] = oc * kx * ky - sa * kz
    R[:, 0, 2] = oc * kx * kz + sa * ky
    R[:, 1, 0] = oc * ky * kx + sa * kz
    R[:, 1, 1] = ca + oc * ky * ky
    R[:, 1, 2] = oc * ky * kz - sa * kx
    R[:, 2, 0] = oc * kz * kx - sa * ky
    R[:, 2, 1] = oc * kz * ky + sa * kx
    R[:, 2, 2] = ca + oc * kz * kz

    R[small] = np.eye(3)
    return R


def build_obs_flat(observations, gcp_3d):
    """
    Convert the observations list to flat numpy arrays for fully-vectorised BA.

    Called once before least_squares; the returned dict is passed as a static
    argument to ba_residuals (and does NOT change between iterations).

    Parameters
    ──────────
    observations : list of (frame_local_idx, 'gcp'|'free', point_idx, px, py)
    gcp_3d       : (G, 3) fixed GCP world coordinates

    Returns  (dict)
    ───────
    gcp_fi    : (Ng,)    frame indices of GCP observations
    gcp_pts3d : (Ng, 3)  fixed 3-D world coords (copied from gcp_3d)
    gcp_pi    : (Ng,)    GCP local index  (for error reporting)
    gcp_obs2d : (Ng, 2)  observed pixel coords
    free_fi   : (Nf,)    frame indices of free-point observations
    free_pi   : (Nf,)    free-point local index (indexes into free_3d block)
    free_obs2d: (Nf, 2)  observed pixel coords
    """
    gcp_fi_l,  gcp_pts_l, gcp_pi_l, gcp_obs_l  = [], [], [], []
    free_fi_l, free_pi_l, free_obs_l            = [], [], []

    for fi, kind, pi, px, py in observations:
        if kind == 'gcp':
            gcp_fi_l.append(fi)
            gcp_pts_l.append(gcp_3d[pi])
            gcp_pi_l.append(pi)
            gcp_obs_l.append([px, py])
        else:
            free_fi_l.append(fi)
            free_pi_l.append(pi)
            free_obs_l.append([px, py])

    def _arr(lst, dtype, shape2=None):
        a = np.array(lst, dtype)
        return a.reshape(-1, shape2) if shape2 is not None else a

    return {
        'gcp_fi':    _arr(gcp_fi_l,  np.int32),
        'gcp_pts3d': _arr(gcp_pts_l, np.float64, 3),
        'gcp_pi':    _arr(gcp_pi_l,  np.int32),
        'gcp_obs2d': _arr(gcp_obs_l, np.float64, 2),
        'free_fi':   _arr(free_fi_l, np.int32),
        'free_pi':   _arr(free_pi_l, np.int32),
        'free_obs2d':_arr(free_obs_l, np.float64, 2),
    }


def build_jac_sparsity(n_frames, n_free, obs_flat, intr_cfg):
    """
    Build the sparse Jacobian sparsity pattern for scipy least_squares (trf).

    Row ordering matches ba_residuals: GCP obs rows first, free obs rows after.
    Called once before least_squares; not in the hot-path.
    """
    from scipy.sparse import lil_matrix

    gcp_n    = len(obs_flat['gcp_fi'])
    free_n   = len(obs_flat['free_fi'])
    n_res    = 2 * (gcp_n + free_n)
    n_params = 6 * n_frames + 3 * n_free + intr_cfg.n_params

    A = lil_matrix((n_res, n_params), dtype=np.int8)

    # GCP obs: rows 0 .. 2*gcp_n-1  — depend on camera pose only
    for i, fi in enumerate(obs_flat['gcp_fi']):
        r = 2 * i
        A[r:r + 2, 6 * fi: 6 * fi + 6] = 1

    # Free obs: rows 2*gcp_n .. n_res-1 — camera pose + 3-D point
    for i in range(free_n):
        r   = 2 * (gcp_n + i)
        fi  = int(obs_flat['free_fi'][i])
        pt0 = 6 * n_frames + 3 * int(obs_flat['free_pi'][i])
        A[r:r + 2, 6 * fi: 6 * fi + 6] = 1
        A[r:r + 2, pt0: pt0 + 3]        = 1

    # Free intrinsics: every residual depends on them
    if intr_cfg.any_free:
        i0 = 6 * n_frames + 3 * n_free
        A[:, i0:n_params] = 1

    return A.tocsr()


def ba_residuals(params, n_frames, n_free, obs_flat, intr_cfg: IntrinsicsConfig):
    """
    Fully-vectorised residual for scipy.optimize.least_squares.

    No Python loop — all frames projected in one numpy pass via
    _rodrigues_batch + einsum.

    Parameter layout
    ─────────────────
    params = [rv_0(3), tv_0(3), ..., rv_{N-1}(3), tv_{N-1}(3),
              X_free_0(3), ..., X_free_{M-1}(3),
              <free intrinsics>]

    Arguments
    ──────────
    n_frames : number of camera frames
    n_free   : number of free (non-GCP) 3D points
    obs_flat : pre-built dict from build_obs_flat()
    intr_cfg : IntrinsicsConfig

    Returns
    ────────
    1-D residual array  [Δx_0, Δy_0, Δx_1, Δy_1, …]  (N_obs coppie interleaved)
    """
    poses   = params[:6 * n_frames].reshape(n_frames, 6)
    rvecs   = poses[:, :3]   # (n_frames, 3)
    tvecs   = poses[:, 3:]   # (n_frames, 3)

    free_3d = (params[6 * n_frames: 6 * n_frames + 3 * n_free].reshape(n_free, 3)
               if n_free > 0 else np.zeros((0, 3), np.float64))

    if intr_cfg.any_free:
        cmat, dist = intr_cfg.unpack(params[6 * n_frames + 3 * n_free:])
    else:
        cmat, dist = intr_cfg.fixed()

    gcp_n  = len(obs_flat['gcp_fi'])
    free_n = len(obs_flat['free_fi'])
    if gcp_n + free_n == 0:
        return np.zeros(0, np.float64)

    # Assemble one big array of 3-D points and their frame indices
    if gcp_n > 0 and free_n > 0:
        all_pts3d = np.vstack([obs_flat['gcp_pts3d'],
                                free_3d[obs_flat['free_pi']]])
        all_obs2d = np.vstack([obs_flat['gcp_obs2d'], obs_flat['free_obs2d']])
        all_fi    = np.concatenate([obs_flat['gcp_fi'], obs_flat['free_fi']])
    elif gcp_n > 0:
        all_pts3d = obs_flat['gcp_pts3d']
        all_obs2d = obs_flat['gcp_obs2d']
        all_fi    = obs_flat['gcp_fi']
    else:
        all_pts3d = free_3d[obs_flat['free_pi']]
        all_obs2d = obs_flat['free_obs2d']
        all_fi    = obs_flat['free_fi']

    # All rotation matrices at once — no per-frame cv2 call
    R_all = _rodrigues_batch(rvecs)          # (n_frames, 3, 3)
    R_obs = R_all[all_fi]                    # (N_obs, 3, 3)
    t_obs = tvecs[all_fi]                    # (N_obs, 3)

    # Camera-space coords
    pts_cam = np.einsum('nij,nj->ni', R_obs, all_pts3d) + t_obs  # (N_obs, 3)
    z  = np.maximum(pts_cam[:, 2], 1e-6)   # clamp: punto dietro la camera durante BA
    x  = pts_cam[:, 0] / z
    y  = pts_cam[:, 1] / z

    # Brown distortion
    k1, k2, p1, p2, k3 = dist[0], dist[1], dist[2], dist[3], dist[4]
    r2 = x*x + y*y;  r4 = r2*r2;  r6 = r4*r2
    rad = 1.0 + k1*r2 + k2*r4 + k3*r6
    xd  = x*rad + 2*p1*x*y + p2*(r2 + 2*x*x)
    yd  = y*rad + p1*(r2 + 2*y*y) + 2*p2*x*y

    fx, fy, cx, cy = cmat[0, 0], cmat[1, 1], cmat[0, 2], cmat[1, 2]
    proj = np.stack([fx*xd + cx, fy*yd + cy], axis=1)   # (N_obs, 2)

    return (proj - all_obs2d).ravel()


def reprojection_errors_per_point(params, n_frames, n_free, obs_flat,
                                  intr_cfg: IntrinsicsConfig):
    """
    RMS reprojection error per point.  Same interface as ba_residuals.
    Returns {('gcp'|'free', point_idx): rms_px}.
    """
    res = ba_residuals(params, n_frames, n_free, obs_flat, intr_cfg)
    if len(res) == 0:
        return {}

    gcp_n  = len(obs_flat['gcp_fi'])
    free_n = len(obs_flat['free_fi'])

    sq = (res.reshape(-1, 2) ** 2).sum(axis=1)   # (N_obs,) squared errors

    per_point: dict = {}
    for i in range(gcp_n):
        per_point.setdefault(('gcp',  int(obs_flat['gcp_pi'][i])),  []).append(sq[i])
    for i in range(free_n):
        per_point.setdefault(('free', int(obs_flat['free_pi'][i])), []).append(sq[gcp_n + i])

    return {k: float(np.sqrt(np.mean(v))) for k, v in per_point.items()}