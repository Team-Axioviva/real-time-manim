# 01-場景與相機

> 功能目錄 · 17 頁。

## 專用場景

| 頁面 | 功能 |
| --- | --- |
| [01-MovingCameraScene](專用場景/01-MovingCameraScene.md) | MovingCameraScene · self.camera.frame |
| [02-ThreeDScene](專用場景/02-ThreeDScene.md) | ThreeDScene · set_camera_orientation / move_camera · begin/stop_ambient_camera_rotation、begin/stop_3dillusion_camera_rotation · add/remove_fixed_in_frame_mobjects、add/remove_fixed_orientation_mobjects · SpecialThreeDScene |
| [03-ZoomedScene](專用場景/03-ZoomedScene.md) | ZoomedScene · ZoomedScene.activate_zooming · get_zoom_in_animation / get_zoomed_display_pop_out_animation / get_zoom_factor |
| [04-向量場景VectorScene](專用場景/04-向量場景VectorScene.md) | VectorScene · add_plane / add_axes · add_vector / get_vector · write_vector_coordinates、label_vector、get_vector_label · get_basis_vectors / get_basis_vector_labels · vector_to_coords · lock_in_faded_grid / coords_to_vector / show_ghost_movement |
| [05-線性變換場景](專用場景/05-線性變換場景.md) | LinearTransformationScene · apply_matrix / apply_inverse / apply_transposed_matrix / apply_inverse_transpose · apply_nonlinear_transformation / apply_function · add_title / get_unit_square / add_unit_square · add_vector / write_vector_coordinates / add_transformable_label |

## 場景

| 頁面 | 功能 |
| --- | --- |
| [01-Scene基礎](場景/01-Scene基礎.md) | Scene · Scene.setup · Scene.render · Scene.camera |
| [02-內容上屏](場景/02-內容上屏.md) | Scene.add · Scene.remove · Scene.clear · bring_to_front · Scene.replace |
| [03-播放與等待](場景/03-播放與等待.md) | Scene.play · Wait · Scene.add_updater · Scene.validate_run_time |
| [04-分段字幕與聲音](場景/04-分段字幕與聲音.md) | Scene.add_sound · Scene.next_section · Scene.add_subcaption · interactive_embed |

## 相機

| 頁面 | 功能 |
| --- | --- |
| [01-Camera](相機/01-Camera.md) | Camera · Camera.background_color / Camera.background_opacity · Camera.is_in_frame · Camera.use_z_index · 畫素讀取與手動捕獲 |
| [02-MovingCamera](相機/02-MovingCamera.md) | MovingCamera · MovingCamera.frame_height / frame_width / frame_center · MovingCamera.auto_zoom |
| [03-ThreeDCamera](相機/03-ThreeDCamera.md) | ThreeDCamera · ThreeDCamera 視角引數 · ThreeDCamera.add_fixed_in_frame_mobjects / add_fixed_orientation_mobjects · ThreeDCamera.project_point / project_points · ThreeDCamera.capture_mobjects |

## 配置

| 頁面 | 功能 |
| --- | --- |
| [01-畫質與輸出](配置/01-畫質與輸出.md) | config · background_color |
| [02-畫幅座標](配置/02-畫幅座標.md) | frame_width · top |
| [03-路徑與視窗](配置/03-路徑與視窗.md) | config · out_path |
| [04-ManimCE命令列速查](配置/04-ManimCE命令列速查.md) | 渲染主引數 · 全域性 / 輸出 / 易用性旗標與子命令 · manim 命令 ↔ RTM 呼叫 |
| [05-RTM的錄製與視窗引數](配置/05-RTM的錄製與視窗引數.md) | fast_record_scene(...) · record_scene(...) · MLWindow(w, h, hidden) · MLWindow.enable_fast_record(...) |
