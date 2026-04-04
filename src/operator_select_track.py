import bpy
from bpy.types import Operator
from .lib_blender import get_active_clip


class BlenderPnPSelectTrackByIndexOperator(Operator):
    bl_idname = "blender_pnp.select_track_by_index"
    bl_label = "Select Track by Index"
    bl_description = "Select a track by index"

    index: bpy.props.IntProperty() # pyright: ignore[reportInvalidTypeForm]

    def execute(self, context):
        movie_clip = get_active_clip(context)
        if not movie_clip:
            self.report({'ERROR'}, "No camera or MovieClip found.")
            return {'CANCELLED'}
        tracks = movie_clip.tracking.tracks
        if self.index < 0 or self.index >= len(tracks):
            self.report({'ERROR'}, f"Track index out of range: {self.index}")
            return {'CANCELLED'}
        for t in tracks:
            t.select = False
        tracks[self.index].select = True
        self.report({'INFO'}, f"Track '{tracks[self.index].name}' selected.")




        points = movie_clip.world_tracking.points

        world_point = points[self.index]
        cursor_loc = context.scene.cursor.location
        cursor_loc.x = world_point.X
        cursor_loc.y = world_point.Y
        cursor_loc.z = world_point.Z
        return {'FINISHED'}



def register():
    bpy.utils.register_class(BlenderPnPSelectTrackByIndexOperator)


def unregister():
    bpy.utils.unregister_class(BlenderPnPSelectTrackByIndexOperator)