import time
from collections.abc import Callable
from typing import Any

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

from src.config import DEFAULT_CONFIG, ensure_model, get_config_path, load_config, save_config
from src.gestures import GestureEngine
from src.hud import draw_cheat_sheet, draw_hand_keypoints, draw_hud_frame, draw_overlays
from src.os_actions import (
    AutoYieldController,
    get_screen_size,
    init_dpi_awareness,
    play_feedback_beep,
)

WINDOW_TITLE = "AirFlick"


class AirFlickTracker:
    """Main webcam + MediaPipe tracking loop (supports background System Tray mode)."""

    def __init__(
        self,
        camera_index: int = 0,
        tray_mode: bool = False,
        start_minimized: bool = False,
        on_state_change: Callable[[], None] | None = None,
        on_quit_request: Callable[[], None] | None = None,
    ) -> None:
        init_dpi_awareness()
        self.camera_index = camera_index
        self.tray_mode = tray_mode
        self.on_state_change = on_state_change
        self.on_quit_request = on_quit_request

        self.screen_w, self.screen_h = get_screen_size()
        self.cfg: dict[str, Any] = load_config()
        save_config(self.cfg)

        self.paused = False
        self.running = False
        self.preview_visible = not start_minimized
        self.show_cheat_sheet = False

        self.auto_yield = AutoYieldController()
        self.engine = GestureEngine(self.cfg, self.screen_w, self.screen_h)

    def _notify_state_change(self) -> None:
        if self.on_state_change is not None:
            self.on_state_change()

    def _beep(self, kind: str) -> None:
        if bool(self.cfg.get("sound_feedback", True)):
            play_feedback_beep(kind)

    def persist_config(self) -> None:
        self.cfg["margin_x"] = round(float(self.cfg["margin_x"]), 3)
        self.cfg["margin_y"] = round(float(self.cfg["margin_y"]), 3)
        self.cfg["scroll_speed_mult"] = round(float(self.cfg["scroll_speed_mult"]), 2)
        save_config(self.cfg)

    def toggle_pause(self) -> None:
        self.paused = not self.paused
        self.auto_yield.sync()
        self._beep("pause" if self.paused else "resume")
        self._notify_state_change()

    def set_preview_visible(self, visible: bool) -> None:
        self.preview_visible = visible
        if not visible:
            self.show_cheat_sheet = False
        self._notify_state_change()

    def toggle_preview(self) -> None:
        self.set_preview_visible(not self.preview_visible)

    def open_cheat_sheet(self) -> None:
        self.preview_visible = True
        self.show_cheat_sheet = True
        self._notify_state_change()

    def set_hand_mode(self, mode: str) -> None:
        if mode in ("AUTO", "Right", "Left"):
            self.cfg["hand_mode"] = mode
            self.persist_config()
            self._beep("toggle")
            self._notify_state_change()

    def toggle_option(self, key: str) -> None:
        if key in self.cfg and isinstance(self.cfg[key], bool):
            self.cfg[key] = not self.cfg[key]
            if key == "auto_yield_enabled":
                self.auto_yield.sync(clear_timer=True)
            self.persist_config()
            self._beep("toggle")
            self._notify_state_change()

    def reset_config(self) -> None:
        self.cfg = DEFAULT_CONFIG.copy()
        self.engine.reconfigure_filters(self.cfg)
        save_config(self.cfg)
        self.engine.set_banner("CONFIG RESET TO DEFAULT", time.perf_counter() + 1.2)
        self._beep("reset")
        self._notify_state_change()

    def _open_camera(self) -> cv2.VideoCapture:
        cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap = cv2.VideoCapture(self.camera_index)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    def _create_landmarker(self, model_path: str) -> vision.HandLandmarker:
        base_options = mp_python.BaseOptions(model_asset_path=model_path)
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.6,
            min_hand_presence_confidence=0.6,
            min_tracking_confidence=0.6,
        )
        return vision.HandLandmarker.create_from_options(options)

    def _handle_key(self, key: int) -> bool:
        """Process OpenCV preview keyboard shortcuts. Return False to quit."""
        if key == 27:  # Esc
            if self.show_cheat_sheet:
                self.show_cheat_sheet = False
                return True
            if self.tray_mode:
                self.set_preview_visible(False)
                return True
            return False
        if key in (ord("q"), ord("Q")):
            if self.on_quit_request is not None:
                self.on_quit_request()
            return False
        if key in (ord("g"), ord("G")):
            self.show_cheat_sheet = not self.show_cheat_sheet
        elif key in (ord("+"), ord("=")):
            self.cfg["margin_x"] = min(0.35, float(self.cfg["margin_x"]) + 0.02)
            self.cfg["margin_y"] = min(0.35, float(self.cfg["margin_y"]) + 0.02)
            self.persist_config()
        elif key == ord("-"):
            self.cfg["margin_x"] = max(0.05, float(self.cfg["margin_x"]) - 0.02)
            self.cfg["margin_y"] = max(0.05, float(self.cfg["margin_y"]) - 0.02)
            self.persist_config()
        elif key == ord("]"):
            self.cfg["scroll_speed_mult"] = min(
                3.0, round(float(self.cfg["scroll_speed_mult"]) + 0.2, 1)
            )
            self.persist_config()
        elif key == ord("["):
            self.cfg["scroll_speed_mult"] = max(
                0.4, round(float(self.cfg["scroll_speed_mult"]) - 0.2, 1)
            )
            self.persist_config()
        elif key in (ord("m"), ord("M")):
            order = {"AUTO": "Right", "Right": "Left", "Left": "AUTO"}
            self.set_hand_mode(order.get(str(self.cfg["hand_mode"]), "AUTO"))
        elif key in (ord("w"), ord("W")):
            self.toggle_option("thumb_wiper_enabled")
        elif key in (ord("y"), ord("Y")):
            self.toggle_option("auto_yield_enabled")
        elif key in (ord("l"), ord("L")):
            self.toggle_option("lock_enabled")
        elif key in (ord("p"), ord("P")):
            self.toggle_pause()
        elif key in (ord("s"), ord("S")):
            self.toggle_option("invert_scroll")
        elif key in (ord("h"), ord("H")):
            self.toggle_option("show_hud")
        elif key in (ord("r"), ord("R")):
            self.reset_config()
        return True

    def stop(self) -> None:
        self.running = False

    def run(self) -> None:
        model_path = ensure_model()
        landmarker = self._create_landmarker(model_path)
        cap = self._open_camera()

        last_ts = 0
        prev_frame_time = time.perf_counter()
        fps = 30.0
        window_open = False
        self.running = True

        print(f"AirFlick started | Config: {get_config_path()}")
        print(
            "Keys: G Cheat Sheet | (+/-) Frame | ([/]) Scroll Speed | M Hand | W Thumb Wiper | "
            "Y Auto-Yield | S Invert | L Snap Lock | R Reset | P Pause | H HUD | Esc Hide | Q Quit"
        )

        try:
            while self.running:
                ret, frame = cap.read()
                if not ret:
                    time.sleep(0.01)
                    continue

                frame = cv2.flip(frame, 1)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

                now = time.perf_counter()
                dt = min(now - prev_frame_time, 0.1)
                prev_frame_time = now
                fps = 0.9 * fps + 0.1 * (1.0 / max(dt, 1e-5))

                ts_ms = int(now * 1000)
                if ts_ms <= last_ts:
                    ts_ms = last_ts + 1
                last_ts = ts_ms

                auto_yield_enabled = bool(self.cfg["auto_yield_enabled"])
                yielding, triggered_reset, rem = self.auto_yield.update(
                    now, auto_yield_enabled, self.paused
                )
                if triggered_reset:
                    self.engine.reset(release_drag=True)

                result = landmarker.detect_for_video(mp_image, ts_ms)
                show_hud = bool(self.cfg["show_hud"])

                if (not self.paused) and (not yielding) and result.hand_landmarks:
                    lm = result.hand_landmarks[0]
                    gesture_res = self.engine.process(lm, result.handedness, now, dt, self.cfg)
                    if gesture_res.cursor_target is not None:
                        self.auto_yield.move_cursor(*gesture_res.cursor_target)

                    status = gesture_res.status
                    debug_info = gesture_res.debug_info
                    banner_active = gesture_res.banner_active

                    if self.preview_visible and show_hud:
                        draw_overlays(frame, gesture_res.overlays, lm)
                        draw_hand_keypoints(frame, lm, gesture_res.keypoint_colors)
                else:
                    self.engine.reset(release_drag=True)
                    if self.paused:
                        status = "PAUSED"
                    elif yielding:
                        status = f"PHYSICAL MOUSE ({rem:.1f}s)"
                    else:
                        status = "NO HAND"
                    banner_active = now < self.engine.banner_until
                    if banner_active:
                        status = self.engine.banner_text
                    debug_info = (
                        f"1E:({self.engine.filter_x.min_cutoff:.1f},{self.engine.filter_x.beta:.0f}) "
                        f"YLD:{'ON' if auto_yield_enabled else 'OFF'}"
                    )

                if self.preview_visible:
                    if show_hud:
                        draw_hud_frame(
                            frame,
                            float(self.cfg["margin_x"]),
                            float(self.cfg["margin_y"]),
                            status,
                            debug_info,
                            fps,
                            yielding,
                            banner_active,
                        )
                    if self.show_cheat_sheet:
                        draw_cheat_sheet(frame)

                    cv2.imshow(WINDOW_TITLE, frame)
                    window_open = True

                    # Detect window close button (X)
                    if cv2.getWindowProperty(WINDOW_TITLE, cv2.WND_PROP_VISIBLE) < 1:
                        if self.tray_mode:
                            self.set_preview_visible(False)
                            cv2.destroyAllWindows()
                            window_open = False
                            continue
                        break

                    key = cv2.waitKey(1) & 0xFF
                    if key != 255 and not self._handle_key(key):
                        break
                elif window_open:
                    cv2.destroyAllWindows()
                    window_open = False
        finally:
            self.running = False
            self.persist_config()
            self.engine.reset(release_drag=True)
            cap.release()
            cv2.destroyAllWindows()
            landmarker.close()