import bpy


class BlenderPnPSyncPointOperator(bpy.types.Operator):
    bl_idname = "blender_pnp.sync_points"
    bl_label = "Sync PnP Points"
    bl_description = "Synchronize PnP points with tracking data"

    def execute(self, context):
        cam = context.camera
        if not cam or not cam.background_images or len(cam.background_images) == 0:
            self.report({'WARNING'}, "Nessun MovieClip trovato nella camera.")
            return {'CANCELLED'}
        movie_clip = cam.background_images[0].clip
        if not movie_clip or not hasattr(movie_clip, "world_tracking"):
            self.report({'WARNING'}, "MovieClip non valido o world_tracking mancante.")
            return {'CANCELLED'}
        points = movie_clip.world_tracking.points
        tracks = movie_clip.tracking.tracks
        # Sincronizza: aggiungi o rimuovi punti per corrispondere ai track
        while len(points) < len(tracks):
            item = points.add()
            item.X = 0.0
            item.Y = 0.0
            item.Z = 0.0
        while len(points) > len(tracks):
            points.remove(len(points)-1)
        self.report({'INFO'}, f"Sincronizzati {len(points)} punti con {len(tracks)} track.")
        return {'FINISHED'}


def registration(unregister=False):
    if not unregister:
        bpy.utils.register_class(BlenderPnPSyncPointOperator)
    else:
        bpy.utils.unregister_class(BlenderPnPSyncPointOperator)
