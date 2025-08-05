import bpy
from bpy.types import Operator


class BlenderPnPSelectTrackByIndexOperator(Operator):
    bl_idname = "blender_pnp.select_track_by_index"
    bl_label = "Select Track by Index"
    bl_description = "Seleziona un track in base all'indice fornito"

    index: bpy.props.IntProperty()

    def execute(self, context):
        camera = context.camera
        if not camera or not camera.background_images:
            self.report({'ERROR'}, "Nessuna camera o Movie Clip trovata.")
            return {'CANCELLED'}
        movie_clip = camera.background_images[0].clip
        tracks = movie_clip.tracking.tracks
        if self.index < 0 or self.index >= len(tracks):
            self.report({'ERROR'}, f"Indice track fuori range: {self.index}")
            return {'CANCELLED'}
        for t in tracks:
            t.select = False
        tracks[self.index].select = True
        self.report({'INFO'}, f"Track '{tracks[self.index].name}' selezionato.")




        points = movie_clip.world_tracking.points

        world_point = points[self.index]
        cursor_loc = context.scene.cursor.location
        cursor_loc.x = world_point.X
        cursor_loc.y = world_point.Y
        cursor_loc.z = world_point.Z
        return {'FINISHED'}



def registration(unregister=False):
    if not unregister:
        bpy.utils.register_class(BlenderPnPSelectTrackByIndexOperator)
    else:
        bpy.utils.unregister_class(BlenderPnPSelectTrackByIndexOperator)