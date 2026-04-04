import bpy
from bpy.props import CollectionProperty, PointerProperty, FloatProperty, BoolProperty


class BlenderPNPWorldPoint(bpy.types.PropertyGroup):
    X : FloatProperty(name="X Coordinate") # pyright: ignore[reportInvalidTypeForm]
    Y : FloatProperty(name="Y Coordinate") # pyright: ignore[reportInvalidTypeForm]
    Z : FloatProperty(name="Z Coordinate") # pyright: ignore[reportInvalidTypeForm]
    error : FloatProperty(name="Reprojection Error", default=0.0, description="Error in pixels between projected and observed point") # pyright: ignore[reportInvalidTypeForm]
    is_gcp : BoolProperty(
        name="GCP",
        description="Ground Control Point — coordinate 3D fisse, usate come hard constraint nel Bundle Adjustment",
        default=False,
    ) # pyright: ignore[reportInvalidTypeForm]
    lock_x : BoolProperty(
        name="Lock X",
        description="Lock X coordinate during Bundle Adjustment (fixed)",
        default=False,
    ) # pyright: ignore[reportInvalidTypeForm]
    lock_y : BoolProperty(
        name="Lock Y",
        description="Lock Y coordinate during Bundle Adjustment (fixed)",
        default=False,
    ) # pyright: ignore[reportInvalidTypeForm]
    lock_z : BoolProperty(
        name="Lock Z",
        description="Lock Z coordinate during Bundle Adjustment (fixed)",
        default=False,
    ) # pyright: ignore[reportInvalidTypeForm]

class BlenderPNPOptions(bpy.types.PropertyGroup):
    calibrate : BoolProperty(name="Solve Intrinsics Parameters", default=True) # pyright: ignore[reportInvalidTypeForm]
    calibrate_f : BoolProperty(name="Calibrate Focal Length", default=True) # pyright: ignore[reportInvalidTypeForm]
    calibrate_cxy : BoolProperty(name="Calibrate Optical Center", default=False) # pyright: ignore[reportInvalidTypeForm]
    calibrate_k1 : BoolProperty(name="Calibrate Distortion K1", default=False) # pyright: ignore[reportInvalidTypeForm]
    calibrate_k2 : BoolProperty(name="Calibrate Distortion K2", default=False) # pyright: ignore[reportInvalidTypeForm]
    calibrate_k3 : BoolProperty(name="Calibrate Distortion K3", default=False) # pyright: ignore[reportInvalidTypeForm]


class BlenderPNPProperties(bpy.types.PropertyGroup):
    active  : bpy.props.IntProperty(name="Active Point Index", default=0) # pyright: ignore[reportInvalidTypeForm]
    points  : CollectionProperty(type=BlenderPNPWorldPoint) # pyright: ignore[reportInvalidTypeForm]
    options : PointerProperty(type=BlenderPNPOptions, name="Calibration Options") # pyright: ignore[reportInvalidTypeForm]
    error   : FloatProperty(name="Reprojection Error", default=0.0,
                            description="Error in pixels between projected and observed point") # pyright: ignore[reportInvalidTypeForm]
    camera  : PointerProperty(
        type=bpy.types.Object,
        name="Camera",
        description="Camera di riferimento per il solve PnP/BA",
        poll=lambda self, obj: obj.type == 'CAMERA',
    ) # pyright: ignore[reportInvalidTypeForm]



classes = (
    BlenderPNPWorldPoint,
    BlenderPNPOptions,
    BlenderPNPProperties,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.MovieClip.world_tracking = PointerProperty(type=BlenderPNPProperties, name="PnP Properties")


def unregister():
    del bpy.types.MovieClip.world_tracking
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)