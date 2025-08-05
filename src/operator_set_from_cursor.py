import bpy


class BlenderPnPSetWorldPointFromCursorOperator(bpy.types.Operator):
    bl_idname = "blender_pnp.set_world_point_from_cursor"
    bl_label = "Set World Point from Cursor"
    bl_description = "Imposta le coordinate del world point dalla posizione del 3D Cursor"

    index: bpy.props.IntProperty()

    def execute(self, context):
        cam = getattr(context, "camera", None)
        if not cam or not cam.background_images or len(cam.background_images) == 0:
            self.report({'WARNING'}, "Nessun MovieClip trovato nella camera.")
            return {'CANCELLED'}
        movie_clip = cam.background_images[0].clip
        if not movie_clip or not hasattr(movie_clip, "world_tracking"):
            self.report({'WARNING'}, "MovieClip non valido o world_tracking mancante.")
            return {'CANCELLED'}
        points = movie_clip.world_tracking.points
        try:
            idx = int(self.index)
        except Exception:
            self.report({'ERROR'}, "Parametro index non valido.")
            return {'CANCELLED'}
        if idx < 0 or idx >= len(points):
            self.report({'WARNING'}, "Indice punto non valido.")
            return {'CANCELLED'}
        cursor_loc = context.scene.cursor.location
        world_point = points[idx]
        world_point.X = cursor_loc.x
        world_point.Y = cursor_loc.y
        world_point.Z = cursor_loc.z
        self.report({'INFO'}, f"World Point {idx} impostato su Cursor: {cursor_loc}")
        return {'FINISHED'}


def registration(unregister=False):
    if not unregister:
        bpy.utils.register_class(BlenderPnPSetWorldPointFromCursorOperator)
    else:
        bpy.utils.unregister_class(BlenderPnPSetWorldPointFromCursorOperator)