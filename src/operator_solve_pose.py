import bpy
from bpy.types import Context, MovieClip, Camera, Object, MovieTrackingCamera

from .lib_opencv import solve_all, solve_pose


def build_camera_intrinsics(tracking_camera: MovieTrackingCamera, size):
    """
    Constructs the camera intrinsics matrix.

    :param tracking_camera: The camera tracking data.
    :param size: Size of the movie clip (width, height).
    """
    import numpy as np
    focal_length_pixels = tracking_camera.focal_length_pixels
    principal_point_x, principal_point_y = tracking_camera.principal_point_pixels
    size_x, size_y = size

    fx = focal_length_pixels
    fy = focal_length_pixels  # Assuming square pixels, fx = fy


    # Blender: bottom-left origin, OpenCV: top-left origin
    cx = principal_point_x
    cy = size_y - principal_point_y  # Adjusting for Blender's coordinate system

    cmatrix = [
        [fx, 0, cx],
        [0, fy, cy],
        [0, 0, 1]
    ]

    #raise Exception(f"Camera intrinsics matrix: {cmatrix}")

    return np.array(cmatrix, dtype='double')


def distorsion_coefficients(tracking_camera):
    """
    Constructs the distortion coefficients array.

    :param tracking_camera: The camera tracking data.
    :return: Distortion coefficients as a numpy array.
    """
    import numpy as np
    return np.array([
        tracking_camera.k1,
        tracking_camera.k2,
        0,  # p1
        0,  # p2
        tracking_camera.k3
    ], dtype='double')


def prepare_camera(camera_object: Object, camera_matrix, camera_parameters, size):
    camera = camera_object.data
    movie_clip: MovieClip = camera.background_images[0].clip

    camera_object.matrix_world = camera_matrix
    if camera_parameters is not None:
        movie_clip.tracking.camera.distortion_model = 'BROWN'
        movie_clip.tracking.camera.focal_length_pixels = camera_parameters['focal_length_px']
        movie_clip.tracking.camera.principal_point_pixels = camera_parameters['principal_point_px']
        movie_clip.tracking.camera.brown_k1 = camera_parameters['distortion_k1']
        movie_clip.tracking.camera.brown_k2 = camera_parameters['distortion_k2']
        movie_clip.tracking.camera.brown_k3 = camera_parameters['distortion_k3']

    camera.type = 'PERSP'
    camera.lens = movie_clip.tracking.camera.focal_length
    camera.sensor_width = movie_clip.tracking.camera.sensor_width
    camera.sensor_height = movie_clip.tracking.camera.sensor_width * size[1] / size[0]
    camera.shift_x = (size[0]*0.5 - movie_clip.tracking.camera.principal_point_pixels[0])
    camera.shift_y = (size[1]*0.5 - movie_clip.tracking.camera.principal_point_pixels[1])
    camera.show_background_images = True
    camera_object.lock_location = (True, True, True)
    camera_object.lock_rotation = (True, True, True)
    camera_object.hide_select = True

    bg = camera.background_images[0]
    bg.frame_method = 'CROP' 
    bg.display_depth = 'FRONT'
    bg.clip_user.use_render_undistorted = True


def store_errors(movie_clip: MovieClip, reprojection_errors):
    """
    Stores the reprojection errors in the context for later use.

    :param context: The Blender context.
    :param errors: The reprojection errors to store.
    """

    avg_repr_error = reprojection_errors["avg_repr_error"]
    repr_errors = reprojection_errors["repr_errors"]

    try:
        movie_clip.world_tracking.error = avg_repr_error
    except Exception as e:
        raise RuntimeError(f"Failed to set world tracking error: {avg_repr_error}") from e

    for i, point in enumerate(movie_clip.world_tracking.points):
        point.error = repr_errors[i] if i < len(repr_errors) else -1.0  # Default to -1 if not enough errors are provided

    return




class BlenderPnPSolveCameraPose(bpy.types.Operator):
    bl_idname = "blender_pnp.solve_camera_pose"
    bl_label = "Solve Camera Pose"
    bl_description = "Solve camera extrinsics using markers and 3D points"
    bl_options = {'UNDO'}
    
    def execute(self, context: Context):
        camera = getattr(context, "camera", None)
        camera_object = getattr(context, "object", None)

        if not camera or not camera.background_images or len(camera.background_images) == 0:
            self.report({'WARNING'}, "No MovieClip found in the camera.")
            return {'CANCELLED'}
        
        # Get the first movie clip from the camera's background images
        movie_clip: MovieClip = camera.background_images[0].clip
        size = movie_clip.size
        tracking_camera = movie_clip.tracking.camera
        flags = movie_clip.world_tracking.options


        # marker coordinates in pixels
        points2d = [list(track.markers[0].co) for track in movie_clip.tracking.tracks]
        points2d = [[marker[0]*size[0], size[1]-marker[1]*size[1]] for marker in points2d]

        # points3d in world coordinates
        points3d = [movie_clip.world_tracking.points[i] for i in range(len(points2d))]
        points3d = [[point.X, point.Y, point.Z] for point in points3d]


        intrinsics = build_camera_intrinsics(tracking_camera, size)
        distorsion_coeff = distorsion_coefficients(tracking_camera)


        if not flags.calibrate:
            reprojection_errors, camera_matrix = solve_pose(points3d, points2d, intrinsics, distorsion_coeff, size)
            camera_parameters = None
        else:
            reprojection_errors, camera_matrix, camera_parameters = solve_all(points3d, points2d, intrinsics, distorsion_coeff, size, flags)



        prepare_camera(camera_object, camera_matrix, camera_parameters, size)
        store_errors(movie_clip, reprojection_errors)

        return {'FINISHED'}


def registration(unregister=False):
    if not unregister:
        bpy.utils.register_class(BlenderPnPSolveCameraPose)
    else:
        bpy.utils.unregister_class(BlenderPnPSolveCameraPose)