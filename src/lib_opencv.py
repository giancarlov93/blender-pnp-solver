
from mathutils import Matrix, Vector


def opencv_matrix_to_blender(rvec, tvec):
    """
    Converts OpenCV rotation vector and translation vector to Blender's matrix format.

    :param rvec: Rotation vector from OpenCV.
    :param tvec: Translation vector from OpenCV.
    :return: Blender's 4x4 transformation matrix.
    """

    import cv2 as cv

    # Ensure rvec and tvec are single vectors, not lists
    # This is necessary because OpenCV can return lists of vectors

    tvec = Vector(tvec)  # Convert to Blender Vector
    rmat = Matrix(cv.Rodrigues(rvec)[0]) # Convert rotation vector to rotation matrix

    # blender2opencv camera conversion 
    R_bcam2cv = Matrix(
        ((1, 0, 0),
         (0, -1, 0),
         (0, 0, -1)))
    
    # calculate transform in world coordinates
    R_cv2world = rmat.transposed()
    rot = R_cv2world @ R_bcam2cv
    loc =  -1 * R_cv2world @ tvec

    bl_camera_matrix = Matrix.Translation(loc) @ rot.to_4x4()

    return bl_camera_matrix



def solve_pose(points3d, _points2d, camintr, distcoef, size):
    import cv2 as cv
    import numpy as np


    points3d = np.asarray([points3d], dtype='float32')
    points2d = np.asarray([_points2d], dtype='float32')
    camintr = np.asarray(camintr, dtype='float32')
    distcoef = np.asarray(distcoef, dtype='float32')
    size = (size[0], size[1])  # Ensure size is a tuple of integers


    avg_repr_error, rvecs, tvecs, error = cv.solvePnPGeneric( points3d, points2d, camintr, distcoef, flags = cv.SOLVEPNP_SQPNP)      

    rvec, tvec, error = rvecs[0], tvecs[0], error[0] # Ensure we are using the first solution

    # Calcolo e stampa errori di riproiezione per ogni punto
    points3dproj, _ = cv.projectPoints(points3d, rvec, tvec, camintr, distcoef)
    repr_errors = []
    for i, (proj_point, image_point) in enumerate(zip(points3dproj, _points2d)):
        dx = proj_point[0][0] - image_point[0]
        dy = proj_point[0][1] - image_point[1]

        pairerror = ((dx) ** 2 + (dy) ** 2) ** 0.5
        repr_errors.append(pairerror)

    


    bl_camera_matrix = opencv_matrix_to_blender(rvecs[0], tvecs[0])
    reprojection_errors = {
        'avg_repr_error': error,
        'repr_errors': repr_errors
    }

    return reprojection_errors, bl_camera_matrix




def solve_all(points3d, _points2d, camintr, distcoef, size, flags):
    import cv2 as cv
    import numpy as np
    

    points3d = np.asarray([points3d], dtype='float32')
    points2d = np.asarray([_points2d], dtype='float32')
    camintr = np.asarray(camintr, dtype='float32')
    distcoef = np.asarray([distcoef], dtype='float32')
    size = (size[0], size[1])  # Ensure size is a tuple of integers


    cv_flags = 0
    cv_flags += cv.CALIB_USE_INTRINSIC_GUESS
    #cv_flags += cv.CALIB_USE_EXTRINSIC_GUESS
    cv_flags += cv.CALIB_FIX_ASPECT_RATIO
    cv_flags += cv.CALIB_ZERO_TANGENT_DIST
    cv_flags += cv.CALIB_FIX_K4
    cv_flags += cv.CALIB_FIX_K5
    cv_flags += cv.CALIB_FIX_K6
    cv_flags += cv.CALIB_FIX_S1_S2_S3_S4
    cv_flags += cv.CALIB_FIX_TAUX_TAUY

    if not flags.calibrate_f: cv_flags += cv.CALIB_FIX_FOCAL_LENGTH
    if not flags.calibrate_cxy: cv_flags += cv.CALIB_FIX_PRINCIPAL_POINT
    if not flags.calibrate_k1: cv_flags += cv.CALIB_FIX_K1
    if not flags.calibrate_k2: cv_flags += cv.CALIB_FIX_K2
    if not flags.calibrate_k3: cv_flags += cv.CALIB_FIX_K3


    #raise Exception(camintr)

    #_, rvecs, tvecs, _ = cv.solvePnPGeneric( points3d, points2d, camintr, distcoef, flags = cv.SOLVEPNP_SQPNP)      

    errors, camintr, distcoef, rvecs, tvecs = cv.calibrateCamera(points3d, points2d, size, camintr, distcoef, flags = cv_flags )

    error, rvec, tvec = errors, rvecs[0], tvecs[0]  # Use the first solution


    points3dproj, _ = cv.projectPoints(points3d, rvec, tvec, camintr, distcoef)
    repr_errors = []
    for i, (proj_point, image_point) in enumerate(zip(points3dproj, _points2d)):
        dx = proj_point[0][0] - image_point[0]
        dy = proj_point[0][1] - image_point[1]

        pairerror = ((dx) ** 2 + (dy) ** 2) ** 0.5
        repr_errors.append(pairerror)

    #raise Exception(f"Reprojection errors: {camintr}")


    #raise Exception(f"Reprojection errors: {distcoef}")
    camera_focal_length_px = camintr[0][0]
    camera_principal_point_px = [camintr[0][2], size[1]-camintr[1][2]]
    distorsion_k1 = distcoef[0][0]
    distorsion_k2 = distcoef[0][1]
    distorsion_k3 = distcoef[0][4]



    reprojection_errors = {
        'avg_repr_error': error,
        'repr_errors': repr_errors
    }

    camera_matrix = opencv_matrix_to_blender(rvecs[0], tvecs[0])

    camera_parameters = {
        'focal_length_px': camera_focal_length_px,
        'principal_point_px': camera_principal_point_px,
        'distortion_k1': distorsion_k1,
        'distortion_k2': distorsion_k2,
        'distortion_k3': distorsion_k3
    }



    return reprojection_errors, camera_matrix, camera_parameters