import bpy

class BlenderPnPImagePathOperator(bpy.types.Operator):
    bl_idname = "blender_pnp.image_path_operator"
    bl_label = "Scegli Immagine"
    bl_description = "Seleziona un file immagine e aggiorna il percorso"
    bl_options = {'REGISTER', 'UNDO'}

    filepath : bpy.props.StringProperty(subtype="FILE_PATH")

    def execute(self, context):
        camera = context.camera
        # Carica il file come Movie Clip
        try:
            movie_clip = bpy.data.movieclips.load(self.filepath)
        except Exception as e:
            self.report({'ERROR'}, f"Impossibile caricare il Movie Clip: {e}")
            return {'CANCELLED'}
        
        movie_clip.tracking.camera.distortion_model = 'BROWN'

        # Imposta il Movie Clip come background della camera
        camera.show_background_images = True
        # Rimuovi eventuali background esistenti
        camera.background_images.clear()
        bg = camera.background_images.new()
        bg.source = 'MOVIE_CLIP'
        bg.clip = movie_clip
        return {'FINISHED'}

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}


def registration(unregister=False):
    if not unregister:
        bpy.utils.register_class(BlenderPnPImagePathOperator)
    else:
        bpy.utils.unregister_class(BlenderPnPImagePathOperator)