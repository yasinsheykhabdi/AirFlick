import time
from typing import Any

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

from src.config import DEFAULT_CONFIG, ensure_model, get_config_path, load_config, save_config
from src.gestures import GestureEngine
from src.hud import draw_hand_keypoints, draw_hud_frame, draw_overlays
from src.os_actions import AutoYieldController, get_screen_size, init_dpi_awareness

WINDOW_TITLE = "AirFlick"


class AirFlickTracker:
    """Main webcam + MediaPipe tracking loop."""

    def __init__(self, camera_index: int = 0) -> None:
        init_dpi_awareness()
        self.camera_index = camera_index
        self.screen_w, self.screen_h = get_screen_size()
        self.cfg: dict[str, Any] = load_config()
        save_config(self.cfg)

        self.paused = False
        self.running = False
        self.auto_yield = AutoYieldController()
        self.engine = GestureEngine(self.cfg, self.screen_w, self.screen_h)

    def persist_config(self) -> None:
        self.cfg["margin_x"] = round(float(self.cfg["margin_x"]), 3)
        self.cfg["margin_y"] = round(float(self.cfg["margin_y"]), 3)
        self.cfg["scroll_speed_mult"] = round(float(self.cfg["scroll_speed_mult"]), 2)
        save_config(self.cfg)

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

    def _handle_key(self, key: int, now: float) -> bool:
        """Process OpenCV preview keyboard shortcuts. Return False to quit."""
        if key in (ord("q"), ord("Q"), 27):
            return False
        if key in (ord("+"), ord("=")):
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
            self.cfg["hand_mode"] = order.get(str(self.cfg["hand_mode"]), "AUTO")
            self.persist_config()
        elif key in (ord("w"), ord("W")):
            self.cfg["thumb_wiper_enabled"] = not bool(self.cfg["thumb_wiper_enabled"])
            self.persist_config()
        elif key in (ord("y"), ord("Y")):
            self.cfg["auto_yield_enabled"] = not bool(self.cfg["auto_yield_enabled"])
            self.auto_yield.sync(clear_timer=True)
            self.persist_config()
        elif key in (ord("l"), ord("L")):
            self.cfg["lock_enabled"] = not bool(self.cfg["lock_enabled"])
            self.persist_config()
        elif key in (ord("p"), ord("P")):
            self.paused = not self.paused
            self.auto_yield.sync()
        elif key in (ord("s"), ord("S")):
            self.cfg["invert_scroll"] = not bool(self.cfg["invert_scroll"])
            self.persist_config()
        elif key in (ord("h"), ord("H")):
            self.cfg["show_hud"] = not bool(self.cfg["show_hud"])
            self.persist_config()
        elif key in (ord("r"), ord("R")):
            self.cfg = DEFAULT_CONFIG.copy()
            self.engine.reconfigure_filters(self.cfg)
            save_config(self.cfg)
            self.engine.set_banner("CONFIG RESET TO DEFAULT", now + 1.2)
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
        self.running = True

        print(f"AirFlick started | Config: {get_config_path()}")
        print(
            "Keys: (+/-) Frame | ([/]) Scroll Speed | M Hand | W Thumb Wiper | "
            "Y Auto-Yield | S Invert | L Snap Lock | R Reset | P Pause | H HUD | Q Quit"
        )

        try:
            while self.running:
                ret, frame = cap.read()
                if not ret:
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

                    if show_hud:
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

                cv2.imshow(WINDOW_TITLE, frame)
                key = cv2.waitKey(1) & 0xFF
                if not self._handle_key(key, now):
                    break
        finally:
            self.running = False
            self.persist_config()
            self.engine.reset(release_drag=True)
            cap.release()
            cv2.destroyAllWindows()
            landmarker.close()