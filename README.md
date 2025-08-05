## What is PnP?

**Perspective-n-Point (PnP) is the problem of estimating a camera's position and orientation (pose) from a set of known 3D points and their corresponding 2D projections in an image**. [Wikipedia](https://en.wikipedia.org/wiki/Perspective-n-Point)

Inputs are:
- a set of 3D world points,
- their matching 2D image coordinates,
- the camera intrinsic parameters (focal length, principal point, distortion if available).

Output is the camera pose (rotation + translation) that best explains the 2D-3D correspondences. In practice, at least 4 non-coplanar correspondences are required for a unique solution; more points improve robustness. 
This add-on calls OpenCV's PnP implementations (e.g., solvePnP / solvePnPGeneric) to compute the pose.


*This add-on has been largely inspired by [image-matcher](https://github.com/K-Meech/image-matcher). Given it has not been updated in a while, this is my shot to implement a PnP camera matcher inside Blender with improved usability.*


## Installation

Install as a Blender add-on (user install):

1. Download the provided .zip package
2. In Blender: Edit > Preferences > Add-ons > Install... and select the zip file.
3. Enable the add-on from the Add-ons list. The panels are available in the 3D View / relevant editor where the add-on registers its UI.
4. **Install OpenCV from the settings panel**


## Usage (inside Blender)

After enabling the add-on you should find two UI panels:
 
- `panel_module_settings.py` — module-level settings. (located in the add-on settings page; allows you to install the required OpenCV dependency)
- `panel_pnp_settings.py` — PnP solver settings and controls. **(located in the Camera Properties panel — this is where the main solver controls are)**

1. Prepare your workspace; for the smoothest workflow you'll need:
    1. Outliner and Properties panels
    2. 3D View
    3. Movie Clip Editor - Tracking - Clip
2. Add a camera to your scene, select it, and open the Camera tab in the Properties panel.
3. Locate the "Perspective-n-Point Settings" panel.
4. Load an image using the provided button.
5. Add markers in the Movie Clip Editor.
6. Use the provided button to "sync" the markers with the add-on.
7. For each marker, place the 3D cursor on the real-world coordinates of the corresponding 2D marker and use the provided button to capture its position.
8. (Optional) enable the camera intrinsics solver (you will need at least 6 2D markers).
9. **Solve!**
10. Now your camera will be aligned to your 3D model. The add-on will automatically add your image as a background for the camera.

Notes:
- If you know some camera intrinsics (like focal length) you can provide those in the Movie Clip Editor
- You can reset your camera intrinsics using the provided button if you get a bad solution (if you chose to let the add-on estimate your camera intrinsics, the markers should be spatially distributed in your image)

**A step-by-step video will be uploaded in the future**

# Contributing

**Contributions are welcome and encouraged**.


1. Clone the repository in a directory of your choice.
2. Install required dependencies:

    ```sh
    # If you are using pip
    pip install fake-bpy-module opencv-python

    # If you are using "uv" package manager
    uv sync
    ```

3. Run "makelink_macos.sh" if you are on macOS, or "makelink_windows.bat" if you are on Windows (this will create a symlink in your Blender's add-on directory).
4. Enable the add-on in Blender.
5. **You are ready to rock!** Every time you want to test a change, just disable and re-enable the add-on.

### Future work
- [ ] Improve handling of 2D markers deletion
- [ ] Add option to capture the 3D coordinate from an empty (alternative to 3D cursor)
- [ ] Read focal length from EXIF data
- [ ] Add button to export undistorted image
- [ ] Code cleanup and code flow explaination



## Project layout

Files in `src/` grouped by filename prefix:

- panel_ (UI panels)
	- `panel_pnp_settings.py` — PnP solver settings and controls.
	- `panel_module_settings.py` — module-level settings and add-on preferences.

- operator_ (Blender operators)
	- `operator_image_path.py` — manage and register image paths.
	- `operator_select_track.py` — select tracks in the UI.
	- `operator_set_from_cursor.py` — set values from the 3D cursor.
	- `operator_solution_reset.py` — reset current PnP solution/state.
	- `operator_solve_pose.py` — execute the PnP solver using OpenCV.
	- `operator_sync_point.py` — synchronize 2D/3D points between image and scene.

- lib_ (helper libraries)
	- `lib_blender.py` — Blender-specific helpers and registration utilities.
	- `lib_opencv.py` — OpenCV related utilities (wrapping PnP and cv2 usage).
	- `lib_python.py` — general Python helpers and small utilities.

- other
	- `props.py` — Blender property definitions used across panels and operators.
	- `__init__.py` — package initialization and add-on registration entrypoint.

**Project structure documentation will be provided in the future**

# License

This work is released under the GNU General Public License v3.0.
