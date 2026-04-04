"""
panel_module_settings.py

Python dependency management (opencv-python).

Components always registered, regardless of opencv:
    • BlenderPnPAddonSettings  — AddonPreferences with install/uninstall
    • BlenderPnPInstall        — install operator
    • BlenderPnPUninstall      — uninstall operator
    • BlenderPnPDepsGateProps  — panel in Camera > Data, visible only if opencv is MISSING
    • BlenderPnPDepsGateClip   — panel in Clip Editor, visible only if opencv is MISSING

The gate panels disappear automatically after the user installs opencv
and restarts Blender; in their place the addon functional panels appear.
"""

import bpy
from . import ADDON_NAME
from .lib_python import (install_opencv, uninstall_opencv,
                          is_opencv_installed, is_scipy_installed,
                          REQUIRED_PACKAGES)


# ── Operatori install / uninstall ─────────────────────────────────────────────

class BlenderPnPInstall(bpy.types.Operator):
    bl_idname   = "blender_pnp.install_dependencies"
    bl_label    = "Install dependencies"
    bl_description = ("Download and install opencv-python into Blender's Python. "
                      "Requires internet connection. "
                      "Restart Blender when finished.")
    bl_options  = {"REGISTER", "INTERNAL"}

    def execute(self, context):
        self.report({"INFO"}, "Installation in progress…")
        ok, log = install_opencv()
        if ok:
            self.report({"INFO"},
                        "Dependencies installed. Restart Blender to activate the addon.")
        else:
            # Il log completo di pip va in console; un estratto va all'utente
            print("[Blender PnP] pip output:\n" + log)
            self.report({"ERROR"},
                        "Installation failed. Check the system console for details.")
        return {"FINISHED"}


class BlenderPnPUninstall(bpy.types.Operator):
    bl_idname   = "blender_pnp.uninstall_dependencies"
    bl_label    = "Uninstall dependencies"
    bl_description = "Remove opencv-python from Blender's Python."
    bl_options  = {"REGISTER", "INTERNAL"}

    def execute(self, context):
        ok, log = uninstall_opencv()
        if ok:
            self.report({"INFO"}, "Dependencies removed. Restart Blender.")
        else:
            print("[Blender PnP] pip output:\n" + log)
            self.report({"ERROR"}, "Uninstall failed. Check the console.")
        return {"FINISHED"}


# ── AddonPreferences ──────────────────────────────────────────────────────────

class BlenderPnPAddonSettings(bpy.types.AddonPreferences):
    bl_idname = ADDON_NAME

    def draw(self, context):
        layout = self.layout
        if is_opencv_installed():
            col = layout.column()
            col.label(text="Dependencies installed:", icon="CHECKMARK")
            for pkg in REQUIRED_PACKAGES:
                icon = "CHECKMARK" if (pkg != "scipy" or is_scipy_installed()) else "ERROR"
                col.label(text=f"  • {pkg}", icon=icon)
            layout.operator(BlenderPnPUninstall.bl_idname,
                            text="Uninstall all", icon="TRASH")
        else:
            box = layout.box()
            box.label(text="Missing dependencies:", icon="ERROR")
            for pkg in REQUIRED_PACKAGES:
                box.label(text=f"  • {pkg}")
            box.operator(BlenderPnPInstall.bl_idname,
                         text="Install all", icon="IMPORT")


# ── Pannelli gate (visibili solo quando opencv MANCA) ─────────────────────────

def _draw_missing_deps(layout: bpy.types.UILayout):
    box = layout.box()
    box.label(text="Missing dependencies", icon="ERROR")
    for pkg in REQUIRED_PACKAGES:
        box.label(text=f"  • {pkg}", icon="DOT")
    box.operator(BlenderPnPInstall.bl_idname,
                 text="Install dependencies", icon="IMPORT")
    box.label(text="Restart Blender after installation.", icon="INFO")


class BlenderPnPDepsGateProps(bpy.types.Panel):
    """Pannello gate in Camera > Data Properties."""
    bl_idname      = "DATA_PT_blender_pnp_deps"
    bl_label       = "Blender PnP"
    bl_space_type  = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context     = "data"

    @classmethod
    def poll(cls, context):
        return context.camera is not None and not is_opencv_installed()

    def draw(self, context):
        _draw_missing_deps(self.layout)


class BlenderPnPDepsGateClip(bpy.types.Panel):
    """Pannello gate nel Clip Editor (tab PnP GCP)."""
    bl_idname      = "CLIP_PT_blender_pnp_deps"
    bl_label       = "Blender PnP"
    bl_space_type  = 'CLIP_EDITOR'
    bl_region_type = 'UI'
    bl_category    = 'PnP GCP'

    @classmethod
    def poll(cls, context):
        return not is_opencv_installed()

    def draw(self, context):
        _draw_missing_deps(self.layout)


# ── Registrazione ─────────────────────────────────────────────────────────────

_always_registered = [
    BlenderPnPInstall,
    BlenderPnPUninstall,
    BlenderPnPAddonSettings,
    BlenderPnPDepsGateProps,
    BlenderPnPDepsGateClip,
]


def register():
    for cls in _always_registered:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(_always_registered):
        bpy.utils.unregister_class(cls)
