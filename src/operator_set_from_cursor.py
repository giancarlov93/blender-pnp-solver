import bpy
from .lib_blender import get_active_clip


class BlenderPnPSetWorldPointFromCursorOperator(bpy.types.Operator):
    bl_idname = "blender_pnp.set_world_point_from_cursor"
    bl_label = "Set World Point from Cursor"
    bl_description = "Set world point coordinates from 3D Cursor location"

    index: bpy.props.IntProperty() # pyright: ignore[reportInvalidTypeForm]

    def execute(self, context):
        movie_clip = get_active_clip(context)
        if not movie_clip or not hasattr(movie_clip, "world_tracking"):
            self.report({'WARNING'}, "No valid MovieClip found.")
            return {'CANCELLED'}
        points = movie_clip.world_tracking.points
        try:
            idx = int(self.index)
        except Exception:
            self.report({'ERROR'}, "Invalid index parameter.")
            return {'CANCELLED'}
        if idx < 0 or idx >= len(points):
            self.report({'WARNING'}, "Invalid point index.")
            return {'CANCELLED'}
        cursor_loc = context.scene.cursor.location
        world_point = points[idx]
        world_point.X = cursor_loc.x
        world_point.Y = cursor_loc.y
        world_point.Z = cursor_loc.z
        self.report({'INFO'}, f"World point {idx} set from Cursor: {cursor_loc}")
        return {'FINISHED'}


def register():
    bpy.utils.register_class(BlenderPnPSetWorldPointFromCursorOperator)


def unregister():
    bpy.utils.unregister_class(BlenderPnPSetWorldPointFromCursorOperator)