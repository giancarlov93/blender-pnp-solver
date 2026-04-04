"""
panel_clip_editor_gcp.py

Main panel of the Clip Editor — "PnP GCP" tab.

Sections:
    1. Camera        — camera selection, configuration warnings
    2. Intrinsics    — internal parameters, calibration options (collapsible)
    3. GCP Points    — track list with GCP toggle, 3D coords, cursor capture
    4. Solve         — solve buttons, reprojection error
"""
from bpy.types import Context, UILayout, MovieClip, MovieTrackingTrack, Panel
import bpy

from .props import BlenderPNPWorldPoint
from .operator_set_from_cursor import BlenderPnPSetWorldPointFromCursorOperator
from .operator_select_track import BlenderPnPSelectTrackByIndexOperator
from .operator_solve_pose import BlenderPnPSolveCameraPose
from .operator_solution_reset import BlenderPnPResetSolution
from .operator_joint_ba import PNP_OT_JointBA
from .lib_python import is_scipy_installed


# ─────────────────────────────────────────────────────────────────────────────
# Helper di disegno
# ─────────────────────────────────────────────────────────────────────────────

def _draw_track_row(layout: UILayout, track: MovieTrackingTrack,
                    point3d: BlenderPNPWorldPoint, index: int):
    is_selected = track.select
    box = layout.box()
    # Highlight only the marker name when selected (not the whole box)
    # Header: name | GCP toggle | error
    row = box.row()
    col_name = row.column()
    col_name.alert = is_selected
    col_name.prop(track, "name", text="", emboss=False,
                  icon='TRACKING_FORWARDS_SINGLE')
    icon_gcp = 'EMPTY_AXIS' if point3d.is_gcp else 'DECORATE_UNLOCKED'
    col_err = row.column()
    col_gcp = row.column()
    col_gcp.prop(point3d, "is_gcp", text="GCP", toggle=True, icon=icon_gcp)
    if point3d.error > 0:
        col_err.label(text=f"{point3d.error:.2f} px", icon='ERROR')

    # Coordinate 3D — abilitazione per asse: abilita se GCP o se il relativo
    # lock è attivo (così l'utente può inserire il valore bloccato).
    row = box.row(align=True)
    col_x = row.column()
    col_x.enabled = point3d.is_gcp or getattr(point3d, 'lock_x', False)
    col_x.prop(point3d, "X", text="X")

    col_y = row.column()
    col_y.enabled = point3d.is_gcp or getattr(point3d, 'lock_y', False)
    col_y.prop(point3d, "Y", text="Y")

    col_z = row.column()
    col_z.enabled = point3d.is_gcp or getattr(point3d, 'lock_z', False)
    col_z.prop(point3d, "Z", text="Z")

    # Lock toggles (useful for BA): only visible for free points (not GCP)
    if not point3d.is_gcp:
        lock_row = box.row(align=True)
        lock_row.label(text="Lock:")
        lock_row.prop(point3d, "lock_x", text="X")
        lock_row.prop(point3d, "lock_y", text="Y")
        lock_row.prop(point3d, "lock_z", text="Z")

    # Azioni
    row = box.row(align=True)
    row.operator(BlenderPnPSelectTrackByIndexOperator.bl_idname,
                 text="Select", icon="RESTRICT_SELECT_OFF").index = index
    
    sub = row.row(align=True)
    sub.enabled = point3d.is_gcp
    sub.operator(BlenderPnPSetWorldPointFromCursorOperator.bl_idname,
                 text="Set from Cursor", icon="PIVOT_CURSOR").index = index


# ─────────────────────────────────────────────────────────────────────────────
# Pannello principale
# ─────────────────────────────────────────────────────────────────────────────

class BlenderPnPClipEditorPanel(Panel):
    bl_idname      = "CLIP_PT_blender_pnp_solve"
    bl_label       = "Blender PnP"
    bl_space_type  = 'CLIP_EDITOR'
    bl_region_type = 'UI'
    bl_category    = 'PnP GCP'

    @classmethod
    def poll(cls, context: Context):
        return getattr(context, 'space_data', None) is not None

    def draw(self, context: Context):
        layout = self.layout
        clip: MovieClip = getattr(context, 'edit_movieclip', None)

        if clip is None:
            layout.label(text="No clip loaded.", icon='INFO')
            return

        world_tr = clip.world_tracking

        # ── 1. Camera ─────────────────────────────────────────────────────
        self._draw_camera_section(layout, context, clip, world_tr)

        cam_obj = world_tr.camera
        if cam_obj is None:
            return  # without a camera we cannot proceed

        # ── 2. Intrinsics ─────────────────────────────────────────────────
        self._draw_intrinsics_section(layout, clip)

        # ── 3. Punti GCP ──────────────────────────────────────────────────
        ready = self._draw_points_section(layout, clip, world_tr)
        if not ready:
            return

        # ── 4. Solve ──────────────────────────────────────────────────────
        self._draw_solve_section(layout, clip, world_tr)

    # ── Sezioni ───────────────────────────────────────────────────────────────

    def _draw_camera_section(self, layout, context, clip, world_tr):
        box = layout.box()
        box.label(text="Camera", icon='CAMERA_DATA')

        box.prop(world_tr, "camera", text="")

        cam_obj = world_tr.camera
        if cam_obj is None:
            box.label(text="Select a camera for solving.", icon='INFO')
            return

        camera = cam_obj.data

        # Warning: clip non impostato come background
        has_bg = (camera.background_images
                  and any(bg.clip == clip for bg in camera.background_images))
        if not has_bg:
            row = box.row()
            row.alert = True
            row.label(text="Clip not set as camera background.", icon='ERROR')
            box.operator("blender_pnp.assign_clip_to_camera",
                         text="Assign clip to camera", icon='IMAGE_DATA')

        # Warning: risoluzione rendering
        rx, ry = context.scene.render.resolution_x, context.scene.render.resolution_y
        if rx != clip.size[0] or ry != clip.size[1]:
            row = box.row()
            row.alert = True
            row.label(text=f"Render {rx}×{ry} ≠ clip {clip.size[0]}×{clip.size[1]}",
                      icon='ERROR')
            box.operator("blender_pnp.sync_resolution",
                         text=f"Set to {clip.size[0]}×{clip.size[1]}", icon='FULLSCREEN_ENTER')

        # Warning: modello distorsione
        if clip.tracking.camera.distortion_model != 'BROWN':
            row = box.row()
            row.alert = True
            row.label(text="Distortion model not BROWN", icon='ERROR')
            box.prop(clip.tracking.camera, "distortion_model", text="Model")

    def _draw_intrinsics_section(self, layout, clip):
        tc = clip.tracking.camera
        options = clip.world_tracking.options

        header, panel = layout.box().panel("pnp_intrinsics", default_closed=True)
        header.label(text="Intrinsics", icon='DRIVER_DISTANCE')
        header.prop(options, "calibrate", text="Calibrate", toggle=True)
        header.operator(BlenderPnPResetSolution.bl_idname, text="Reset", icon='BACK')

        if panel is None:
            return

        grid = panel.grid_flow(columns=5, even_columns=True, align=True)
        labels = ["f", "cx,cy", "k1", "k2", "k3"]
        flags  = ["calibrate_f", "calibrate_cxy", "calibrate_k1",
                  "calibrate_k2", "calibrate_k3"]
        props  = ["focal_length", "principal_point",
                  "brown_k1", "brown_k2", "brown_k3"]

        for lbl, flag, prop in zip(labels, flags, props):
            col = grid.column()
            if options.calibrate:
                col.prop(options, flag, text=lbl, toggle=True)
            else:
                col.label(text=lbl)
            col.prop(tc, prop, text="")

    def _draw_points_section(self, layout, clip, world_tr) -> bool:
        """Ritorna True se i punti sono in numero sufficiente."""
        tracks = clip.tracking.tracks
        points = world_tr.points
        n_tracks = len(tracks)
        n_points = len(points)

        if n_tracks == 0:
            layout.label(text="No tracks in clip.", icon='INFO')
            return False

        n_gcp  = sum(1 for p in points if p.is_gcp)
        n_free = n_points - n_gcp

        header, panel = layout.box().panel("pnp_points", default_closed=False)
        row = header.row()
        row.label(text="Points", icon='EMPTY_AXIS')
        row.label(text=f"GCP: {n_gcp}   Free: {n_free}")

        if panel is not None:
            gcp_idx  = [i for i, p in enumerate(points) if p.is_gcp]
            free_idx = [i for i, p in enumerate(points) if not p.is_gcp]

            if gcp_idx:
                panel.label(text="Ground Control Points:", icon='EMPTY_AXIS')
                for i in gcp_idx:
                    _draw_track_row(panel, tracks[i], points[i], i)

            if free_idx:
                panel.separator()
                panel.label(text="Free tracks (BA):", icon='TRACKING')
                for i in free_idx:
                    _draw_track_row(panel, tracks[i], points[i], i)

        return True

    def _draw_solve_section(self, layout, clip, world_tr):
        options = world_tr.options
        points  = world_tr.points
        n_gcp   = sum(1 for p in points if p.is_gcp)
        n_pts   = len(points)
        min_pts = 6 if options.calibrate else 4

        layout.separator()

        # Solve Pose (PnP frame corrente)
        col = layout.column()
        col.enabled = n_pts >= min_pts
        col.operator(BlenderPnPSolveCameraPose.bl_idname,
                 text="Solve Pose (current frame)", icon='POSE_HLT')

        # Joint BA
        col = layout.column()
        col.enabled = n_gcp >= 4
        if not is_scipy_installed():
            col.operator(PNP_OT_JointBA.bl_idname,
                         text="Joint BA (scipy missing)", icon='CON_ROTLIMIT')
            layout.label(text="Install scipy for Bundle Adjustment.", icon='INFO')
        else:
            col.operator(PNP_OT_JointBA.bl_idname,
                         text="Joint Bundle Adjustment", icon='CON_ROTLIMIT')
        if n_gcp < 4:
            layout.label(text="Mark ≥4 tracks as GCP for BA.", icon='INFO')

        # Errore
        if world_tr.error > 0:
            layout.separator()
            layout.label(
                text=f"Mean error: {world_tr.error:.3f} px",
                icon='CHECKMARK',
            )


def register():
    bpy.utils.register_class(BlenderPnPClipEditorPanel)

def unregister():
    bpy.utils.unregister_class(BlenderPnPClipEditorPanel)
