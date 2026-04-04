import bpy


def show_warning(message, title="Attenzione"):
    """
    Mostra un avviso popup in Blender con il messaggio specificato.
    """
    def draw(self, context):
        self.layout.label(text=message)
    bpy.context.window_manager.popup_menu(draw, title=title, icon='ERROR')


def get_solve_camera(context, clip=None):
    """
    Restituisce il camera Object da usare per il solve, cercando in ordine:
    1. context.object  (se è una CAMERA — funziona dal Properties panel)
    2. clip.world_tracking.camera  (camera memorizzata sul clip)
    """
    obj = getattr(context, "object", None)
    if obj and obj.type == 'CAMERA':
        return obj

    if clip is not None:
        stored = getattr(clip.world_tracking, "camera", None)
        if stored and stored.type == 'CAMERA':
            return stored

    return None


def get_active_clip(context):
    """
    Restituisce il MovieClip attivo indipendentemente dal contesto corrente.

    Funziona da:
    • Camera Properties  (context.camera.background_images[0].clip)
    • Clip Editor        (context.edit_movieclip  /  context.space_data.clip)
    """
    # Camera Properties context
    camera = getattr(context, "camera", None)
    if camera and getattr(camera, "background_images", None):
        clip = camera.background_images[0].clip if camera.background_images else None
        if clip:
            return clip

    # Clip Editor context
    clip = getattr(context, "edit_movieclip", None)
    if clip:
        return clip

    space = getattr(context, "space_data", None)
    if space and getattr(space, "clip", None):
        return space.clip

    return None


def principal_to_shift(principal_px, size):
    """Convert principal point in pixels (Blender bottom-left origin) to
    Blender camera `shift_x, shift_y` (fractions of image size).

    - `principal_px`: (cx, cy) in pixels with origin at bottom-left.
    - `size`: (width, height) in pixels.

    Returns `(shift_x, shift_y)` where positive `shift_x` moves the image
    in the same visual direction as Blender expects for a principal point
    located left of center.
    """
    if principal_px is None:
        return 0.0, 0.0
    cx, cy = principal_px
    w, h = size
    shift_x = (w * 0.5 - float(cx)) / float(w)
    shift_y = (h * 0.5 - float(cy)) / float(h)
    return shift_x, shift_y

