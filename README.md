# Blender PnP Solver

A Blender add-on for **Perspective-n-Point (PnP) camera pose estimation** with optional **Bundle Adjustment**, powered by OpenCV and SciPy.

Given a set of 2D image markers and their known 3D world coordinates, the solver computes the camera rotation and translation that best explain the correspondences. A minimum of 4 non-coplanar points is required; more points improve accuracy.

*Inspired by [image-matcher](https://github.com/K-Meech/image-matcher).*


## Requirements

- Blender 4.0 or later
- Internet connection for the first-time dependency install


## Installation

1. Download the `.zip` package (or clone and zip the `src/` folder).
2. In Blender: **Edit > Preferences > Add-ons > Install…** and select the zip.
3. Enable the add-on from the list.
4. A banner will appear in the **Movie Clip Editor** asking you to install the required Python packages. Click **Install dependencies** and restart Blender when prompted.

> Dependencies installed: `opencv-python`, `scipy`.


## Workflow

All controls live in the **Movie Clip Editor** — open the **PnP GCP** tab on the right-hand side panel (press `N` if the panel is hidden).

### 1. Set up the clip

1. Open the **Movie Clip Editor** and load your footage/image.
2. In the **PnP GCP** panel, pick the **Camera** object that you want to solve.  
   If the clip is not yet set as that camera's background, click **Assign clip to camera**.
3. If the render resolution doesn't match the clip, click **Set to …×…** to sync it.

### 2. Add and label tracks

1. Place markers on recognisable points in the movie clip (standard Blender tracking workflow).
2. The add-on **automatically synchronises** its internal 3D-point list every time you add or remove tracks — no manual action required.

### 3. Assign 3D coordinates

For each track you want to use as a **Ground Control Point (GCP)**:

1. Toggle **GCP** on for that track.
2. Enter the real-world X / Y / Z coordinates directly, **or** position the 3D cursor in the viewport and click **Set from Cursor**.

Tracks left without GCP enabled become *free* points — their 3D position will be estimated by Bundle Adjustment.

> **Note on free points:** to get a meaningful depth estimate a free track needs to be **observed in at least two frames** (so that triangulation is possible). A track with a single-frame marker will produce an under-determined result whose depth depends entirely on the initial estimate coming from Blender's own tracking reconstruction.

### 4. Solve

| Button | What it does |
|---|---|
| **Solve Pose (current frame)** | PnP solve for the current frame only. Requires ≥ 4 GCP. |
| **Joint Bundle Adjustment** | Simultaneously refines camera pose, intrinsics (if enabled), and free-point positions. Requires ≥ 4 GCP and SciPy. |

The reprojection error (px) is shown after a successful solve.

### 5. Camera intrinsics (optional)

Expand the **Intrinsics** section to review or override focal length, principal point, and Brown distortion coefficients.  
Enable **Calibrate** to let the solver estimate selected parameters automatically (recommended: enable at least *f*; needs ≥ 6 well-distributed GCP points).  
Use **Reset** to clear a bad solution and start over.


## Contributing

1. Clone the repository.
2. Install development dependencies:

    ```sh
    uv sync          # recommended
    # or: pip install fake-bpy-module opencv-python scipy
    ```

3. Copy (or symlink) `src/` into Blender's add-ons directory, **or** run the helper script:

    ```sh
    uv run install_addon.py
    ```

    This copies `src/` into every Blender version found in the standard user config path (works on macOS, Windows, and Linux).

4. Enable the add-on in Blender. To reload after a code change, disable and re-enable it.

### Future work

- [ ] Capture 3D coordinates from an Empty object (alternative to 3D cursor)
- [ ] Read focal length from EXIF metadata
- [ ] Export undistorted image


## Project layout

```
src/
├── __init__.py                 — registration entry point
├── props.py                    — Blender property definitions
│
├── panel_clip_editor_gcp.py    — main UI panel (Movie Clip Editor › PnP GCP tab)
├── panel_module_settings.py    — dependency management (AddonPreferences)
│
├── operator_image_path.py      — assign clip to camera background
├── operator_joint_ba.py        — Joint Bundle Adjustment operator
├── operator_select_track.py    — select a track by index
├── operator_set_from_cursor.py — capture 3D coords from the cursor
├── operator_solution_reset.py  — reset solve state
├── operator_solve_pose.py      — PnP solve (single frame)
├── operator_sync_point.py      — auto-sync track list with 3D-point list (depsgraph handler)
├── operator_sync_resolution.py — match render resolution to clip
│
├── lib_ba.py                   — Bundle Adjustment core (SciPy)
├── lib_blender.py              — Blender helpers
├── lib_opencv.py               — OpenCV / PnP wrappers
└── lib_python.py               — general utilities, dependency checks
```


## License

GNU General Public License v3.0
