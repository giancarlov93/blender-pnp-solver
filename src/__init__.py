ADDON_NAME = str(__name__)

bl_info = {
    "name": "@GV - Blender PnP",
    "author": "Giancarlo Viali",
    "version": (1, 1),
    "blender": (4, 0, 0),
    "location": "View3D > Tool Shelf",
    "description": "Perspective-n-Point camera calibration addon for Blender with Bundle Adjustment.",
    "warning": "Requires opencv-python. Install dependencies from the addon's panel.",
    "wiki_url": "",
    "category": "3D View",
    "support": "COMMUNITY",
}

from .lib_python import is_opencv_installed

# Importa i moduli per la registrazione
from . import panel_module_settings
from . import props
from . import operator_sync_point
from . import operator_image_path
from . import operator_solution_reset
from . import operator_solve_pose
from . import operator_select_track
from . import operator_set_from_cursor
from . import operator_joint_ba
from . import operator_sync_resolution
from . import panel_clip_editor_gcp

# Componenti che dipendono da OpenCV
_opencv_modules = [
    props,
    operator_sync_point,
    operator_image_path,
    operator_solution_reset,
    operator_solve_pose,
    operator_select_track,
    operator_set_from_cursor,
    operator_joint_ba,
    operator_sync_resolution,
    panel_clip_editor_gcp,
]


def register():
    # Registra sempre la gestione dipendenze
    panel_module_settings.register()
    
    # Registra il resto solo se OpenCV è disponibile
    if is_opencv_installed():
        for mod in _opencv_modules:
            mod.register()


def unregister():
    # Disregistra i moduli OpenCV se registrati
    if is_opencv_installed():
        for mod in reversed(_opencv_modules):
            mod.unregister()
            
    # Disregistra sempre la gestione dipendenze
    panel_module_settings.unregister()

    import sys
    for name in [n for n in sys.modules if n.startswith(ADDON_NAME)]:
        del sys.modules[name]
