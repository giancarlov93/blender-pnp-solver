import bpy
from .lib_blender import get_active_clip, get_solve_camera


class BlenderPnPAssignClipToCamera(bpy.types.Operator):
    """Assign the active Clip Editor clip as the selected camera's background."""
    bl_idname  = "blender_pnp.assign_clip_to_camera"
    bl_label   = "Assign Clip to Camera"
    bl_description = "Set the current clip as the background image of the reference camera"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        clip = get_active_clip(context)
        if not clip:
            self.report({'WARNING'}, "No active clip in the Clip Editor.")
            return {'CANCELLED'}

        cam_obj = get_solve_camera(context, clip)
        if not cam_obj:
            self.report({'WARNING'}, "Please select a camera first in the PnP panel.")
            return {'CANCELLED'}

        _assign_clip_to_camera(cam_obj.data, clip)
        self.report({'INFO'}, f"Clip '{clip.name}' assigned to '{cam_obj.name}'.")
        return {'FINISHED'}


def _assign_clip_to_camera(camera_data, movie_clip):
    camera_data.show_background_images = True
    camera_data.background_images.clear()
    bg = camera_data.background_images.new()
    bg.source = 'MOVIE_CLIP'
    bg.clip   = movie_clip
    bg.frame_method = 'CROP'
    bg.display_depth = 'FRONT'
    bg.clip_user.use_render_undistorted = True


classes = (
    BlenderPnPAssignClipToCamera,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
