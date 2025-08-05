import bpy
from .lib_python import install_opencv, uninstall_opencv
from . import ADDON_NAME



class BlenderPnPInstall(bpy.types.Operator):
    bl_idname = "blender_pnp.install_dependencies"
    bl_label = "Install OpenCV"
    bl_description = ("Downloads and installs the required python packages for this add-on. "
                      "Internet connection is needed. Blender may need elevated permissions "
                      "for this to work")
    bl_options = {"REGISTER", "INTERNAL"}



    def execute(self, context):
        install_opencv()
        self.report({"INFO"}, "OpenCV installed successfully. Please restart Blender to apply changes.")
        return {"FINISHED"}
    
class BlenderPnPUninstall(bpy.types.Operator):
    bl_idname = "blender_pnp.uninstall_dependencies"
    bl_label = "Uninstall OpenCV"
    bl_description = ("Uninstalls the required python packages for this add-on.")
    bl_options = {"REGISTER", "INTERNAL"}


    def execute(self, context):
        uninstall_opencv()
        return {"FINISHED"}

class BlenderPnPAddonSettings(bpy.types.AddonPreferences):
    bl_label = "Dependencies"
    bl_idname = ADDON_NAME

    def draw(self, context):
        box = self.layout.box()
        box.label(text="Install OpenCV for Python", icon="INFO")
        box.label(text="This is required for the add-on to work properly.")
        box.operator(BlenderPnPInstall.bl_idname, icon="CONSOLE")
        box.operator(BlenderPnPUninstall.bl_idname, icon="CONSOLE")



def registration(unregister=False):
    if not unregister:
        bpy.utils.register_class(BlenderPnPAddonSettings)
        bpy.utils.register_class(BlenderPnPInstall)
        bpy.utils.register_class(BlenderPnPUninstall)
    else:
        bpy.utils.unregister_class(BlenderPnPUninstall)
        bpy.utils.unregister_class(BlenderPnPInstall)
        bpy.utils.unregister_class(BlenderPnPAddonSettings)