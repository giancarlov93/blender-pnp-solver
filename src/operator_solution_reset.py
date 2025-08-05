import bpy
from bpy.types import Context, MovieClip


class BlenderPnPResetSolution(bpy.types.Operator):
    bl_idname = "blender_pnp.reset_solution"
    bl_label = "Reset Camera Solution"
    bl_description = "Reset the camera solution to default values"
    bl_options = {'UNDO'}
    
    def execute(self, context: Context):
        # Get current camera's background movie clip
        cam = getattr(context, "camera", None)
        if not cam or not cam.background_images or len(cam.background_images) == 0:
            self.report({'WARNING'}, "No MovieClip found in the camera.")
            return {'CANCELLED'}
        movie_clip: MovieClip = cam.background_images[0].clip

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


def registration(unregister=False):
    if not unregister:
        bpy.utils.register_class(BlenderPnPResetSolution)
    else:
        bpy.utils.unregister_class(BlenderPnPResetSolution)