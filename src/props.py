import bpy
from bpy.props import CollectionProperty, PointerProperty, FloatProperty, BoolProperty


class BlenderPNPWorldPoint(bpy.types.PropertyGroup):
    X : FloatProperty(name="X Coordinate")
    Y : FloatProperty(name="Y Coordinate")
    Z : FloatProperty(name="Z Coordinate")
    error : FloatProperty(name="Reprojection Error", default=0.0, description="Error in pixels between projected and observed point")

class BlenderPNPOptions(bpy.types.PropertyGroup):
    calibrate : BoolProperty(name="Solve Intrinsics Parameters", default=True)
    calibrate_f : BoolProperty(name="Calibrate Focal Length", default=True)
    calibrate_cxy : BoolProperty(name="Calibrate Optical Center", default=False)
    calibrate_k1 : BoolProperty(name="Calibrate Distortion K1", default=False)
    calibrate_k2 : BoolProperty(name="Calibrate Distortion K2", default=False)
    calibrate_k3 : BoolProperty(name="Calibrate Distortion K3", default=False)


class BlenderPNPProperties(bpy.types.PropertyGroup):
    active : bpy.props.IntProperty(name="Active Point Index", default=0)
    points : CollectionProperty(type=BlenderPNPWorldPoint)
    options : PointerProperty(type=BlenderPNPOptions, name="Calibration Options")
    error : FloatProperty(name="Reprojection Error", default=0.0, description="Error in pixels between projected and observed point")



def registration(unregister=False):
    if not unregister:
        bpy.utils.register_class(BlenderPNPWorldPoint)
        bpy.utils.register_class(BlenderPNPOptions)
        bpy.utils.register_class(BlenderPNPProperties)
        bpy.types.MovieClip.world_tracking = PointerProperty(type=BlenderPNPProperties, name="PnP Properties")
    else:
        del bpy.types.MovieClip.world_tracking
        bpy.utils.unregister_class(BlenderPNPProperties)
        bpy.utils.unregister_class(BlenderPNPOptions)
        bpy.utils.unregister_class(BlenderPNPWorldPoint)