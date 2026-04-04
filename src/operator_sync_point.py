import bpy
from .lib_blender import get_active_clip


# ── Core sync logic ───────────────────────────────────────────────────────────

def _sync_clip(clip) -> int:
    """Align world_tracking.points to the current tracks of *clip*.
    Returns the final number of points."""
    points = clip.world_tracking.points
    tracks = clip.tracking.tracks
    while len(points) < len(tracks):
        item = points.add()
        item.X = item.Y = item.Z = 0.0
    while len(points) > len(tracks):
        points.remove(len(points) - 1)
    return len(points)


# ── Auto-sync handler ─────────────────────────────────────────────────────────

def _do_auto_sync():
    """Called by the timer, outside the depsgraph update — safe to modify data."""
    for clip in bpy.data.movieclips:
        if not hasattr(clip, "world_tracking"):
            continue
        if len(clip.tracking.tracks) != len(clip.world_tracking.points):
            _sync_clip(clip)
    return None  # do not repeat


@bpy.app.handlers.persistent
def _depsgraph_handler(scene, depsgraph):
    """Fire a one-shot timer whenever any clip is out of sync."""
    for clip in bpy.data.movieclips:
        if not hasattr(clip, "world_tracking"):
            continue
        if len(clip.tracking.tracks) != len(clip.world_tracking.points):
            # Register only if not already queued
            if not bpy.app.timers.is_registered(_do_auto_sync):
                bpy.app.timers.register(_do_auto_sync, first_interval=0.0)
            return


# ── Operator (manual fallback) ────────────────────────────────────────────────

class BlenderPnPSyncPointOperator(bpy.types.Operator):
    bl_idname = "blender_pnp.sync_points"
    bl_label = "Sync PnP Points"
    bl_description = "Synchronize PnP points with tracking data"

    def execute(self, context):
        movie_clip = get_active_clip(context)
        if not movie_clip or not hasattr(movie_clip, "world_tracking"):
            self.report({'WARNING'}, "Invalid MovieClip or missing world_tracking.")
            return {'CANCELLED'}
        n = _sync_clip(movie_clip)
        self.report({'INFO'}, f"Synchronized {n} points.")
        return {'FINISHED'}


def register():
    bpy.utils.register_class(BlenderPnPSyncPointOperator)
    if _depsgraph_handler not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_depsgraph_handler)


def unregister():
    if _depsgraph_handler in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_depsgraph_handler)
    if bpy.app.timers.is_registered(_do_auto_sync):
        bpy.app.timers.unregister(_do_auto_sync)
    bpy.utils.unregister_class(BlenderPnPSyncPointOperator)
