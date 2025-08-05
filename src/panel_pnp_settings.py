import bpy
from bpy.types import Context, UILayout
from bpy.types import MovieClip, Camera, MovieTrackingTrack

from .props import BlenderPNPWorldPoint

from .operator_sync_point import BlenderPnPSyncPointOperator
from .operator_select_track import BlenderPnPSelectTrackByIndexOperator
from .operator_set_from_cursor import BlenderPnPSetWorldPointFromCursorOperator
from .operator_solve_pose import BlenderPnPSolveCameraPose
from .operator_image_path import BlenderPnPImagePathOperator
from .operator_solution_reset import BlenderPnPResetSolution


def render_tracker(main_layout: UILayout, track: MovieTrackingTrack, point3d: BlenderPNPWorldPoint, index):
    main_layout = main_layout.box()


    row = main_layout.row()
    row.alignment = 'EXPAND'
    #row.label(text=f"Track {track.name} ({len(track.markers)} markers)", icon='TRACKING')
    row.prop(track, "name", text="", emboss=False)
    row.label(text=f"error: {point3d.error:.2f} px", icon='ERROR')

    row = main_layout.row()
    row.prop(point3d, "X", text="X")
    row.prop(point3d, "Y", text="Y")
    row.prop(point3d, "Z", text="Z")

    row = main_layout.row()

    row.operator(BlenderPnPSelectTrackByIndexOperator.bl_idname, text="Select Marker", icon="RESTRICT_SELECT_OFF").index = index
    row.operator(BlenderPnPSetWorldPointFromCursorOperator.bl_idname, text="Get XYZ from Cursor", icon="EMPTY_AXIS" ).index = index

    return





class BlenderPnPSettingsPanel(bpy.types.Panel):
    bl_idname = "blender_pnp.settings_panel"
    bl_label = "🟢 Perspective-n-Point Settings"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "data"
    
    @classmethod
    def poll(cls, context: Context):
        return context.camera is not None


    def draw(self, context: Context):
        layout = self.layout
        camera = context.camera



        layout.alignment = 'EXPAND'
        
        # Check if the camera has a MovieClip set, if not, show a warning
        if not camera.background_images:
            layout.operator(BlenderPnPImagePathOperator.bl_idname, text="Setup camera solver", icon="FILE_FOLDER")
            return
        

        bg_image = camera.background_images[0]
        movie_clip: MovieClip = bg_image.clip
        world_tracking = movie_clip.world_tracking
        options = world_tracking.options
        min_points = 6 if options.calibrate else 4
        points2d = len(movie_clip.tracking.tracks) if camera and camera.background_images else 0
        points3d = len(world_tracking.points) if camera and camera.background_images else 0

            



        header, panel = layout.box().panel ("Movie Clip", default_closed=True)
        header.prop(camera.background_images[0], "clip", text="Movie Clip")
        header.operator(BlenderPnPImagePathOperator.bl_idname, text="", icon="FILE_FOLDER")

        if panel is not None: 
            panel.label(text=f"File path: {movie_clip.filepath}", icon="FILE_LARGE")
            panel.label(text=f"Resolution: {movie_clip.size[0]}x{movie_clip.size[1]} px", icon="ORIENTATION_VIEW")

            row = panel.row()
            row.alignment = 'EXPAND'
            row.prop(camera, "show_background_images", text="Show Background", toggle=True, icon='IMAGE_DATA')
            row.prop(bg_image, "alpha", text="Opacity")

        

        if context.scene.render.resolution_x != movie_clip.size[0] or context.scene.render.resolution_y != movie_clip.size[1]:
            box = layout.box()
            box.label(text="Warning: Render resolution mismatch.\nThe image may not be aligned correctly.", icon='ERROR')
            box.label(text=f"Movie Clip Size: {movie_clip.size[0]}x{movie_clip.size[1]}", icon='EMPTY_DATA')

            row = box.row()
            row.prop(context.scene.render, "resolution_x", text="Render X")
            row.prop(context.scene.render, "resolution_y", text="Render Y")

        if movie_clip.tracking.camera.distortion_model != 'BROWN':
            layout.label(text="Warning: Camera distortion model is not set to 'Brown'.", icon='ERROR')
            layout.prop(movie_clip.tracking.camera, "distortion_model", text="Distortion Model", icon='ERROR')



        header, panel = layout.box().panel ("Camera Intrinsics", default_closed=True)
        header.label(text="Camera Intrinsics")
        header.prop(options, "calibrate", text="Calibrate", toggle=True)

        if panel is not None:
            panel.label(text="This panel shows the initial camera intrinsics used for the PnP solver and toggle calibration options.")

            grid = panel.grid_flow(columns=3, even_columns=True, even_rows=True, align=False, row_major=False)

            if options.calibrate:
                grid.prop(options, "calibrate_f", text="Calibrate f", emboss=options.calibrate, toggle=True)
                grid.prop(options, "calibrate_cxy", text="Calibrate cx, cy", emboss=options.calibrate, toggle=True)
                grid.prop(options, "calibrate_k1", text="Calibrate k1", emboss=options.calibrate, toggle=True)
                grid.prop(options, "calibrate_k2", text="Calibrate k2", emboss=options.calibrate, toggle=True)
                grid.prop(options, "calibrate_k3", text="Calibrate k3", emboss=options.calibrate, toggle=True)
            else:
                grid.label(text="Fixed Value", icon="ERROR")
                grid.label(text="Fixed Value", icon="ERROR")
                grid.label(text="Fixed Value", icon="ERROR")
                grid.label(text="Fixed Value", icon="ERROR")
                grid.label(text="Fixed Value", icon="ERROR")

            grid.label(text="Focal Length")
            grid.label(text="Principal Point")
            grid.label(text="Brown K1")
            grid.label(text="Brown K2")
            grid.label(text="Brown K3")

            grid.prop(movie_clip.tracking.camera, "focal_length", text="")
            grid.prop(movie_clip.tracking.camera, "principal_point", text="")
            grid.prop(movie_clip.tracking.camera, "brown_k1", text="")
            grid.prop(movie_clip.tracking.camera, "brown_k2", text="")
            grid.prop(movie_clip.tracking.camera, "brown_k3", text="")

        if points2d != points3d:
            layout.label(text="Sync track points", icon='ERROR')
            layout.operator(BlenderPnPSyncPointOperator.bl_idname, text="Sync PnP Points", icon="ADD")
            return
        



        header, panel = layout.box().panel("Points List", default_closed=True)
        header.label(text="Points List")

        if panel is not None:
            for i, (track, point3d) in enumerate(zip(movie_clip.tracking.tracks, movie_clip.world_tracking.points)):
                render_tracker(panel, track, point3d, i)



        if points2d < min_points:
            layout.label(text=f"At least {min_points} points are required to solve the camera pose. Found {points2d}.", icon='ERROR')
            return


        layout.operator(BlenderPnPSolveCameraPose.bl_idname, text="Solve Pose", icon="POSE_HLT")
        layout.operator(BlenderPnPResetSolution.bl_idname, text="Reset Calibration", icon="BACK")

        layout.label(text=f"Average Reprojection Error: {camera.background_images[0].clip.world_tracking.error} px", icon="ERROR")



def registration(unregister=False):
    if not unregister:
        bpy.utils.register_class(BlenderPnPSettingsPanel)
    else:
        bpy.utils.unregister_class(BlenderPnPSettingsPanel)