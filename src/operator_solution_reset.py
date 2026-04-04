import bpy
from bpy.types import Context, MovieClip
from .lib_blender import get_active_clip


class BlenderPnPResetSolution(bpy.types.Operator):
    bl_idname = "blender_pnp.reset_solution"
    bl_label = "Reset Camera Solution"
    bl_description = "Reset the camera solution to default values"
    bl_options = {'UNDO'}

    def execute(self, context: Context):
        movie_clip: MovieClip = get_active_clip(context)
        if not movie_clip:
            self.report({'WARNING'}, "No MovieClip found.")
            return {'CANCELLED'}

        # Resets f, cx, cy, k1, k2, k3 to default values
        tracking_camera = movie_clip.tracking.camera
        tracking_camera.focal_length = 24
        tracking_camera.principal_point = 0, 0
        tracking_camera.k1 = 0.0
        tracking_camera.k2 = 0.0
        tracking_camera.k3 = 0.0
        tracking_camera.brown_k1 = 0.0
        tracking_camera.brown_k2 = 0.0
        tracking_camera.brown_k3 = 0.0
        tracking_camera.brown_k4 = 0.0
        tracking_camera.brown_p1 = 0.0
        tracking_camera.brown_p2 = 0.0

        return {'FINISHED'}


def register():
    bpy.utils.register_class(BlenderPnPResetSolution)


def unregister():
    bpy.utils.unregister_class(BlenderPnPResetSolution)