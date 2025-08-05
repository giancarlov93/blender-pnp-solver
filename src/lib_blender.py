import bpy

def show_warning(message, title="Attenzione"):
    """
    Mostra un avviso popup in Blender con il messaggio specificato.
    """
    def draw(self, context):
        self.layout.label(text=message)
    bpy.context.window_manager.popup_menu(draw, title=title, icon='ERROR')

