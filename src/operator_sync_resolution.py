import bpy
from .lib_blender import get_active_clip


class BlenderPnPSyncResolution(bpy.types.Operator):
    bl_idname   = "blender_pnp.sync_resolution"
    bl_label    = "Sync scene resolution"
    bl_description = "Set the render resolution equal to the active clip's resolution"
    bl_options  = {'UNDO'}

    def execute(self, context):
        clip = get_active_clip(context)
        if not clip:
            self.report({'WARNING'}, "No clip found.")
            return {'CANCELLED'}
        w, h = clip.size
        context.scene.render.resolution_x = w
        context.scene.render.resolution_y = h
        self.report({'INFO'}, f"Resolution set to {w}×{h}.")
        return {'FINISHED'}


def register():
    bpy.utils.register_class(BlenderPnPSyncResolution)


def unregister():
    bpy.utils.unregister_class(BlenderPnPSyncResolution)
