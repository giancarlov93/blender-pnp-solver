ADDON_NAME = str(__name__) # The name of the addon, used for module management, same as the folder name

bl_info = {
    "name": "@GV - Blender PnP",
    "author": "Giancarlo Viali",
    "version": (1, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Tool Shelf",
    "description": "Perspective-n-Point camera calibration addon for Blender.",
    "warning": "This addon requires OpenCV to be installed in your Blender Python environment.",
    "wiki_url": "",
    "category": "3D View",
    "support": "COMMUNITY",
}

from .lib_python import is_opencv_installed


# Import all modules for registration
from .props import registration as props_registration
from .panel_pnp_settings import registration as pnp_settings_panel_registration

from .operator_sync_point import registration as op_add_point_registration
from .operator_image_path import registration as op_image_path_registration
from .operator_solution_reset import registration as op_solution_reset_registration
from .operator_solve_pose import registration as op_solve_pose_registration
from .operator_select_track import registration as op_select_track_by_index_registration
from .operator_set_from_cursor import registration as op_set_world_point_registration
from .panel_module_settings import registration as panel_module_settings_registration





def reset_addon():
    import sys
    for name in [name for name in sys.modules if name.startswith(ADDON_NAME)]:
        del sys.modules[name]

classes = [
    # Props
    props_registration,

    # Operators
    op_add_point_registration,
    op_image_path_registration,
    op_solution_reset_registration,
    op_solve_pose_registration,
    op_select_track_by_index_registration,
    op_set_world_point_registration,

    # Panels
    pnp_settings_panel_registration,
]

def register_components():
    errors = []
    for cls in classes:
        try:
            cls(unregister=False)
        except Exception as e:
            errors.append(f"Error registering {cls.__name__}: {e}")


def unregister_components():
    errors = []

    for cls in reversed(classes):
        try:
            cls(unregister=True)
        except Exception as e:
            errors.append(f"Error unregistering {cls.__name__}: {e}")



def register():
    panel_module_settings_registration()

    if is_opencv_installed():
        register_components()



def unregister():
    unregister_components()

    panel_module_settings_registration(unregister=True)
    reset_addon()





