import bpy
from bpy.types import Context, MovieClip, MovieTrackingCamera, Object

from .lib_opencv import solve_all, solve_pose
from .lib_blender import get_active_clip, get_solve_camera, principal_to_shift


def build_camera_intrinsics(tracking_camera: MovieTrackingCamera, size):
    import numpy as np
    fx = tracking_camera.focal_length_pixels
    fy = tracking_camera.focal_length_pixels
    cx = tracking_camera.principal_point_pixels[0]
    cy = size[1] - tracking_camera.principal_point_pixels[1]
    return np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]], dtype='double')


def distorsion_coefficients(tracking_camera: MovieTrackingCamera):
    import numpy as np
    return np.array([
        tracking_camera.brown_k1, tracking_camera.brown_k2,
        tracking_camera.brown_p1, tracking_camera.brown_p2,
        tracking_camera.brown_k3,
    ], dtype='double')


def prepare_camera(camera_object: Object, movie_clip: MovieClip,
                   camera_matrix, camera_parameters, size):
    """Applica la soluzione alla camera Blender."""
    camera = camera_object.data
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

    # Configure background image first (used to determine if undistorted)
    camera.show_background_images = True
    bg = None
    use_render_undistorted = False
    if camera.background_images:
        bg = camera.background_images[0]
        bg.frame_method = 'CROP'
        bg.display_depth = 'FRONT'
        use_render_undistorted = getattr(bg.clip_user, 'use_render_undistorted', False)

    # Determine principal point in pixels (prefer camera_parameters if provided)
    if camera_parameters is not None and 'principal_point_px' in camera_parameters:
        principal_px = camera_parameters['principal_point_px']
    else:
        principal_px = movie_clip.tracking.camera.principal_point_pixels

    # Convert principal point to Blender camera shifts via helper (correct sign)
    shift_x, shift_y = principal_to_shift(principal_px, size)

    # Detect redundancy: if the background clip is rendered undistorted and the
    # principal point comes from the calibration (camera_parameters), applying
    # an additional shift to the Blender camera may double-count the offset.
    # Also skip tiny shifts.
    redundant = False
    if bg is not None and use_render_undistorted:
        redundant = True

    eps = 1e-6
    if redundant or (abs(shift_x) < eps and abs(shift_y) < eps):
        camera.shift_x = 0.0
        camera.shift_y = 0.0
    else:
        camera.shift_x = shift_x
        camera.shift_y = shift_y

    camera_object.lock_location = (True, True, True)
    camera_object.lock_rotation = (True, True, True)
    camera_object.hide_select = True


def store_errors(movie_clip: MovieClip, reprojection_errors):
    avg_repr_error = reprojection_errors["avg_repr_error"]
    repr_errors    = reprojection_errors["repr_errors"]
    try:
        movie_clip.world_tracking.error = avg_repr_error
    except Exception as e:
        raise RuntimeError(f"Failed to set world tracking error: {avg_repr_error}") from e
    for i, point in enumerate(movie_clip.world_tracking.points):
        point.error = repr_errors[i] if i < len(repr_errors) else -1.0


class BlenderPnPSolveCameraPose(bpy.types.Operator):
    bl_idname   = "blender_pnp.solve_camera_pose"
    bl_label    = "Solve Camera Pose"
    bl_description = "Solve camera extrinsics using markers and 3D points (current frame)"
    bl_options  = {'UNDO'}

    def execute(self, context: Context):
        movie_clip = get_active_clip(context)
        if not movie_clip:
            self.report({'WARNING'}, "No MovieClip found.")
            return {'CANCELLED'}

        camera_object = get_solve_camera(context, movie_clip)
        if not camera_object:
            self.report({'WARNING'},
                        "No reference camera. "
                        "Select one in the PnP panel of the Clip Editor.")
            return {'CANCELLED'}

        size = movie_clip.size
        tracking_camera = movie_clip.tracking.camera
        flags = movie_clip.world_tracking.options

        points2d = [list(track.markers[0].co) for track in movie_clip.tracking.tracks]
        points2d = [[m[0] * size[0], size[1] - m[1] * size[1]] for m in points2d]
        points3d = [[p.X, p.Y, p.Z] for p in movie_clip.world_tracking.points]

        intrinsics = build_camera_intrinsics(tracking_camera, size)
        dist_coeff = distorsion_coefficients(tracking_camera)

        if not flags.calibrate:
            reprojection_errors, camera_matrix = solve_pose(
                points3d, points2d, intrinsics, dist_coeff, size)
            camera_parameters = None
        else:
            reprojection_errors, camera_matrix, camera_parameters = solve_all(
                points3d, points2d, intrinsics, dist_coeff, size, flags)

        prepare_camera(camera_object, movie_clip, camera_matrix, camera_parameters, size)
        store_errors(movie_clip, reprojection_errors)
        return {'FINISHED'}


def register():
    bpy.utils.register_class(BlenderPnPSolveCameraPose)


def unregister():
    bpy.utils.unregister_class(BlenderPnPSolveCameraPose)
