import math
import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from pynput.keyboard import Controller as KeyController
from pynput.keyboard import Key
from pynput.mouse import Button
from pynput.mouse import Controller as MouseController

from src.filters import OneEuroFilter
from src.os_actions import (
    VK_D,
    VK_MEDIA_PLAY_PAUSE,
    VK_TAB,
    VK_VOLUME_DOWN,
    VK_VOLUME_UP,
    XBUTTON1,
    XBUTTON2,
    lock_workstation,
    send_alt_tab,
    send_media_key,
    send_mouse_xbutton,
    send_tab_switch,
    send_win_combo,
)

# Finger bend thresholds with hysteresis (index & middle)
BEND_DOWN_RATIO = 1.02
BEND_DOWN_ANGLE = 135.0
BEND_UP_RATIO = 1.12
BEND_UP_ANGLE = 145.0

# Ring finger bend thresholds (middle click)
RING_BEND_DOWN_RATIO = 1.04
RING_BEND_DOWN_ANGLE = 140.0
RING_BEND_UP_RATIO = 1.12
RING_BEND_UP_ANGLE = 148.0

BEND_DEBOUNCE = 0.05
DRAG_HOLD_TIME = 0.32
RIGHT_COOLDOWN = 0.35
MIDDLE_COOLDOWN = 0.35

# Joystick scroll (V/H with axis lock), volume, zoom, and tab control
MODE_HOLD_TIME = 0.10
SCROLL_DEADZONE = 0.035
SCROLL_H_DEADZONE = 0.045
VOLUME_DEADZONE = 0.035
TAB_DEADZONE = 0.040
ZOOM_DEADZONE = 0.040

# Snap gesture for LockWorkStation
SNAP_ARM_RATIO = 0.42
SNAP_SEP_RATIO = 0.56
SNAP_MID_DROP = 0.24
SNAP_MID_MAX_WRIST = 1.12
SNAP_THUMB_MIN = 1.00
SNAP_MAX_WINDOW = 0.22
SNAP_COOLDOWN = 4.0

# One-shot gestures: 3 (Win+D), 4 (Win+Tab), Back (X1), Forward (X2)
THREE_HOLD_TIME = 0.40
THREE_COOLDOWN = 0.80

THUMB_TUCK_RATIO = 0.86
FOUR_HOLD_TIME = 0.40
FOUR_COOLDOWN = 0.80

SIDE_BTN_HOLD_TIME = 0.28
SIDE_BTN_COOLDOWN = 0.60

# Thumb wiper for Alt+Tab
THUMB_WIPER_PRE_DEG = 17.0
THUMB_WIPER_TRIGGER_DEG = 26.0
THUMB_WIPER_RESET_DEG = 13.0
THUMB_WIPER_CONFIRM = 0.05
THUMB_WIPER_COOLDOWN = 0.25


def dist_2d(a: Any, b: Any) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def joint_angle_deg(a: Any, b: Any, c: Any) -> float:
    v1x, v1y = a.x - b.x, a.y - b.y
    v2x, v2y = c.x - b.x, c.y - b.y
    n1 = math.hypot(v1x, v1y)
    n2 = math.hypot(v2x, v2y)
    if n1 < 1e-6 or n2 < 1e-6:
        return 180.0
    cos_ang = np.clip((v1x * v2x + v1y * v2y) / (n1 * n2), -1.0, 1.0)
    return math.degrees(math.acos(cos_ang))


def finger_bend_metrics(lm: Any, mcp_idx: int, pip_idx: int, tip_idx: int) -> tuple[float, float]:
    ratio = dist_2d(lm[0], lm[tip_idx]) / max(dist_2d(lm[0], lm[pip_idx]), 1e-5)
    angle = joint_angle_deg(lm[mcp_idx], lm[pip_idx], lm[tip_idx])
    return ratio, angle


def is_finger_up(lm: Any, tip_idx: int, pip_idx: int, mult: float = 1.12) -> bool:
    return dist_2d(lm[0], lm[tip_idx]) > dist_2d(lm[0], lm[pip_idx]) * mult


def thumb_tuck_metric(lm: Any) -> float:
    return dist_2d(lm[4], lm[17]) / max(dist_2d(lm[2], lm[17]), 1e-5)


def is_thumb_open(lm: Any, hand_scale: float, relaxed: bool = False) -> bool:
    if relaxed:
        far_from_index = (dist_2d(lm[4], lm[5]) / hand_scale) > 0.34
        extended_len = (dist_2d(lm[2], lm[4]) / hand_scale) > 0.42
        return far_from_index and extended_len
    far_from_index = (dist_2d(lm[4], lm[5]) / hand_scale) > 0.48
    far_from_palm = (dist_2d(lm[4], lm[9]) / hand_scale) > 0.58
    extended_len = (dist_2d(lm[2], lm[4]) / hand_scale) > 0.50
    return far_from_index and far_from_palm and extended_len


def thumb_tilt_deg(lm: Any) -> float:
    dx = lm[4].x - lm[1].x
    dy = lm[1].y - lm[4].y
    return math.degrees(math.atan2(dx, dy))


def angle_diff_deg(cur_deg: float, anchor_deg: float) -> float:
    return ((cur_deg - anchor_deg + 180.0) % 360.0) - 180.0


@dataclass
class GestureResult:
    status: str = "NO HAND"
    debug_info: str = ""
    cursor_target: tuple[int, int] | None = None
    overlays: list[dict[str, Any]] = field(default_factory=list)
    keypoint_colors: list[tuple[int, tuple[int, int, int]]] = field(default_factory=list)
    banner_active: bool = False


class GestureEngine:
    """Stateful hand gesture engine driving cursor movement, clicks, scroll, and shortcuts."""

    def __init__(
        self,
        cfg: dict[str, Any],
        screen_w: int,
        screen_h: int,
        mouse: MouseController | None = None,
        keyboard: KeyController | None = None,
    ) -> None:
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.mouse = mouse or MouseController()
        self.keyboard = keyboard or KeyController()

        self.filter_x = OneEuroFilter(
            min_cutoff=cfg["one_euro_min_cutoff"],
            beta=cfg["one_euro_beta"],
            d_cutoff=cfg["one_euro_d_cutoff"],
        )
        self.filter_y = OneEuroFilter(
            min_cutoff=cfg["one_euro_min_cutoff"],
            beta=cfg["one_euro_beta"],
            d_cutoff=cfg["one_euro_d_cutoff"],
        )

        # Finger bend & click state
        self.index_bent = False
        self.index_bend_start = 0.0
        self.middle_bent = False
        self.middle_bend_start = 0.0
        self.ring_bent = False
        self.ring_bend_start = 0.0

        self.prev_detected_hand = "Right"
        self.left_confirmed = False
        self.is_dragging = False
        self.right_latched = False
        self.last_right_time = 0.0
        self.middle_confirmed = False
        self.last_middle_click_time = 0.0
        self.freeze_until = 0.0

        # Snap state
        self.snap_armed = False
        self.snap_armed_mid_wrist = 0.0
        self.snap_release_time = 0.0
        self.last_snap_time = 0.0

        # Scroll state (vertical + horizontal with axis lock)
        self.scroll_pose_start = 0.0
        self.scroll_anchor_y: float | None = None
        self.scroll_anchor_x: float | None = None
        self.scroll_acc = 0.0
        self.scroll_acc_x = 0.0
        self.scroll_axis: str | None = None

        # Thumb mode (volume + Alt+Tab wiper)
        self.thumb_pose_start = 0.0
        self.thumb_mode_active = False
        self.volume_anchor_y: float | None = None
        self.volume_acc = 0.0
        self.thumb_anchor_angle: float | None = None
        self.thumb_wiper_start = 0.0
        self.thumb_wiper_dir = 0
        self.thumb_wiper_latched = False
        self.last_thumb_wiper_time = 0.0

        # Pinky tab switch
        self.tab_pose_start = 0.0
        self.tab_anchor_x: float | None = None
        self.tab_acc = 0.0

        # Side mouse buttons (Back / Forward)
        self.back_pose_start = 0.0
        self.back_latched = False
        self.last_back_time = 0.0

        self.forward_pose_start = 0.0
        self.forward_latched = False
        self.last_forward_time = 0.0

        # Zoom
        self.zoom_pose_start = 0.0
        self.zoom_anchor_y: float | None = None
        self.last_zoom_time = 0.0

        # Shaka (media), 3 (Win+D), 4 (Win+Tab)
        self.shaka_pose_start = 0.0
        self.shaka_latched = False

        self.three_pose_start = 0.0
        self.three_latched = False
        self.last_three_time = 0.0

        self.four_pose_start = 0.0
        self.four_latched = False
        self.last_four_time = 0.0

        # Status banner
        self.banner_text = ""
        self.banner_until = 0.0

    def reconfigure_filters(self, cfg: dict[str, Any]) -> None:
        self.filter_x = OneEuroFilter(
            cfg["one_euro_min_cutoff"],
            cfg["one_euro_beta"],
            cfg["one_euro_d_cutoff"],
        )
        self.filter_y = OneEuroFilter(
            cfg["one_euro_min_cutoff"],
            cfg["one_euro_beta"],
            cfg["one_euro_d_cutoff"],
        )

    def set_banner(self, text: str, until: float) -> None:
        self.banner_text = text
        self.banner_until = until

    def reset(self, release_drag: bool = True) -> None:
        if release_drag and self.is_dragging:
            self.mouse.release(Button.left)
            self.is_dragging = False
        self.index_bent = False
        self.index_bend_start = 0.0
        self.middle_bent = False
        self.middle_bend_start = 0.0
        self.ring_bent = False
        self.ring_bend_start = 0.0
        self.left_confirmed = False
        self.right_latched = False
        self.middle_confirmed = False
        self.snap_armed = False
        self.snap_release_time = 0.0
        self.scroll_pose_start = 0.0
        self.scroll_anchor_y = None
        self.scroll_anchor_x = None
        self.scroll_acc = 0.0
        self.scroll_acc_x = 0.0
        self.scroll_axis = None
        self.thumb_pose_start = 0.0
        self.thumb_mode_active = False
        self.volume_anchor_y = None
        self.volume_acc = 0.0
        self.thumb_anchor_angle = None
        self.thumb_wiper_start = 0.0
        self.thumb_wiper_dir = 0
        self.thumb_wiper_latched = False
        self.back_pose_start = 0.0
        self.back_latched = False
        self.forward_pose_start = 0.0
        self.forward_latched = False
        self.tab_pose_start = 0.0
        self.tab_anchor_x = None
        self.tab_acc = 0.0
        self.three_pose_start = 0.0
        self.three_latched = False
        self.four_pose_start = 0.0
        self.four_latched = False
        self.zoom_pose_start = 0.0
        self.zoom_anchor_y = None
        self.shaka_pose_start = 0.0
        self.shaka_latched = False
        self.filter_x.reset()
        self.filter_y.reset()

    def process(
        self,
        lm: Any,
        handedness: Any,
        now: float,
        dt: float,
        cfg: dict[str, Any],
    ) -> GestureResult:
        margin_x = float(cfg["margin_x"])
        margin_y = float(cfg["margin_y"])
        scroll_speed_mult = float(cfg["scroll_speed_mult"])
        invert_scroll = bool(cfg["invert_scroll"])
        lock_enabled = bool(cfg["lock_enabled"])
        thumb_wiper_enabled = bool(cfg["thumb_wiper_enabled"])
        auto_yield_enabled = bool(cfg["auto_yield_enabled"])
        hand_mode = str(cfg["hand_mode"])

        status = "NO HAND"
        cursor_target: tuple[int, int] | None = None
        overlays: list[dict[str, Any]] = []

        hand_scale = max(dist_2d(lm[0], lm[9]), 1e-5)

        # Resolve active hand (compensating for horizontally mirrored webcam frame)
        if hand_mode == "AUTO":
            if handedness and handedness[0]:
                mp_label = handedness[0][0].category_name
                detected_hand = "Right" if mp_label == "Left" else "Left"
            else:
                detected_hand = self.prev_detected_hand
        else:
            detected_hand = hand_mode

        if detected_hand != self.prev_detected_hand:
            if self.is_dragging:
                self.mouse.release(Button.left)
                self.is_dragging = False
            self.left_confirmed = False
            self.right_latched = False
            self.middle_confirmed = False
            self.prev_detected_hand = detected_hand

        index_up = is_finger_up(lm, 8, 6, 1.12)
        middle_up = is_finger_up(lm, 12, 10, 1.12)
        ring_up = is_finger_up(lm, 16, 14, 1.12)
        ring_up_fwd = is_finger_up(lm, 16, 14, 1.07)
        pinky_up = is_finger_up(lm, 20, 18, 1.09)

        idx_ratio, idx_angle = finger_bend_metrics(lm, 5, 6, 8)
        mid_ratio, mid_angle = finger_bend_metrics(lm, 9, 10, 12)
        ring_ratio, ring_angle = finger_bend_metrics(lm, 13, 14, 16)

        thumb_tuck_val = thumb_tuck_metric(lm)
        thumb_tucked = thumb_tuck_val < THUMB_TUCK_RATIO
        thumb_open_strict = is_thumb_open(lm, hand_scale, relaxed=False)
        thumb_open_hold = is_thumb_open(lm, hand_scale, relaxed=True)
        cur_thumb_angle = thumb_tilt_deg(lm)

        thumb_mid_ratio = dist_2d(lm[4], lm[12]) / hand_scale
        mid_wrist = dist_2d(lm[12], lm[0]) / hand_scale
        thumb_wrist = dist_2d(lm[4], lm[0]) / hand_scale

        # Independent bend hysteresis for index, middle, and ring fingers
        prev_index_bent = self.index_bent
        if not self.index_bent:
            if idx_ratio < BEND_DOWN_RATIO and idx_angle < BEND_DOWN_ANGLE:
                self.index_bent = True
                self.index_bend_start = now
        elif idx_ratio > BEND_UP_RATIO and idx_angle > BEND_UP_ANGLE:
            self.index_bent = False
            self.index_bend_start = 0.0

        prev_middle_bent = self.middle_bent
        if not self.middle_bent:
            if mid_ratio < BEND_DOWN_RATIO and mid_angle < BEND_DOWN_ANGLE:
                self.middle_bent = True
                self.middle_bend_start = now
        elif mid_ratio > BEND_UP_RATIO and mid_angle > BEND_UP_ANGLE:
            self.middle_bent = False
            self.middle_bend_start = 0.0

        prev_ring_bent = self.ring_bent
        if not self.ring_bent:
            if ring_ratio < RING_BEND_DOWN_RATIO and ring_angle < RING_BEND_DOWN_ANGLE:
                self.ring_bent = True
                self.ring_bend_start = now
        elif ring_ratio > RING_BEND_UP_RATIO and ring_angle > RING_BEND_UP_ANGLE:
            self.ring_bent = False
            self.ring_bend_start = 0.0

        # Ergonomic left/right click mapping per hand
        if detected_hand == "Right":
            lc_bent, lc_prev, lc_start = self.index_bent, prev_index_bent, self.index_bend_start
            rc_bent, rc_prev, rc_start = self.middle_bent, prev_middle_bent, self.middle_bend_start
            lc_name = "INDEX"
        else:
            lc_bent, lc_prev, lc_start = self.middle_bent, prev_middle_bent, self.middle_bend_start
            rc_bent, rc_prev, rc_start = self.index_bent, prev_index_bent, self.index_bend_start
            lc_name = "MIDDLE"

        if lc_bent and not lc_prev:
            self.left_confirmed = False
        elif (not lc_bent) and lc_prev:
            if self.is_dragging:
                self.mouse.release(Button.left)
                self.is_dragging = False
                status = "DROP"
            elif self.left_confirmed:
                self.mouse.click(Button.left, 1)
                status = "LEFT CLICK"
            self.left_confirmed = False

        if rc_bent and not rc_prev:
            self.right_latched = False
        elif (not rc_bent) and rc_prev:
            self.right_latched = False

        # Middle click triggered on ring finger extension
        if self.ring_bent and not prev_ring_bent:
            self.middle_confirmed = False
        elif (not self.ring_bent) and prev_ring_bent:
            if (
                self.middle_confirmed
                and index_up
                and middle_up
                and pinky_up
                and (not self.is_dragging)
                and (now - self.last_middle_click_time >= MIDDLE_COOLDOWN)
            ):
                self.last_middle_click_time = now
                self.mouse.click(Button.middle, 1)
                status = "MIDDLE CLICK"
                self.set_banner("RING -> MIDDLE CLICK", now + 0.7)
            self.middle_confirmed = False

        # 1. Snap detection (thumb + middle) -> LockWorkStation
        snap_fired = False
        if not self.is_dragging:
            if thumb_mid_ratio < SNAP_ARM_RATIO and mid_wrist > 1.00:
                if not self.snap_armed:
                    self.snap_armed = True
                    self.snap_armed_mid_wrist = mid_wrist
                else:
                    self.snap_armed_mid_wrist = max(self.snap_armed_mid_wrist, mid_wrist)
                self.snap_release_time = 0.0
            elif self.snap_armed:
                if self.snap_release_time == 0.0:
                    self.snap_release_time = now

                mid_drop = self.snap_armed_mid_wrist - mid_wrist
                middle_curled = not is_finger_up(lm, 12, 10, 1.06)

                if (
                    thumb_mid_ratio > SNAP_SEP_RATIO
                    and mid_drop >= SNAP_MID_DROP
                    and mid_wrist <= SNAP_MID_MAX_WRIST
                    and middle_curled
                    and thumb_wrist >= SNAP_THUMB_MIN
                ):
                    self.snap_armed = False
                    self.snap_release_time = 0.0
                    self.left_confirmed = False
                    self.right_latched = True
                    self.middle_confirmed = False
                    snap_fired = True

                    if now - self.last_snap_time >= SNAP_COOLDOWN:
                        self.last_snap_time = now
                        if lock_enabled:
                            lock_workstation()
                            self.set_banner("SNAP -> LOCKING PC!", now + 1.4)
                        else:
                            self.set_banner("SNAP DETECTED (LOCK OFF)", now + 1.4)
                        self.freeze_until = now + 0.5
                elif now - self.snap_release_time > SNAP_MAX_WINDOW:
                    self.snap_armed = False
                    self.snap_release_time = 0.0

        # 2. Pose classification
        four_fingers_closed = (
            (not index_up) and (not middle_up) and (not ring_up) and (not pinky_up)
        )

        thumb_cond = thumb_open_hold if self.thumb_mode_active else thumb_open_strict
        is_thumb_only_pose = (
            thumb_cond
            and four_fingers_closed
            and (not self.is_dragging)
            and (not self.snap_armed)
            and (now - self.last_snap_time > 0.6)
        )

        is_fist = four_fingers_closed and (not is_thumb_only_pose)

        is_back_pose = (
            thumb_open_strict
            and index_up
            and (not middle_up)
            and (not ring_up)
            and (not pinky_up)
            and (not self.is_dragging)
            and (not self.index_bent)
            and (not self.snap_armed)
        )

        is_forward_pose = (
            (not index_up)
            and (not middle_up)
            and ring_up_fwd
            and pinky_up
            and (not self.is_dragging)
            and (not self.snap_armed)
        )

        is_pinky_tab_pose = (
            pinky_up
            and (not thumb_open_strict)
            and (not index_up)
            and (not middle_up)
            and (not ring_up_fwd)
            and (not self.is_dragging)
            and (not self.snap_armed)
        )

        is_shaka_pose = (
            thumb_open_strict
            and pinky_up
            and (not index_up)
            and (not middle_up)
            and (not ring_up_fwd)
            and (not self.is_dragging)
        )

        is_scroll_pose = (
            index_up
            and middle_up
            and (not ring_up)
            and (not pinky_up)
            and (not self.is_dragging)
            and (not self.index_bent)
            and (not self.middle_bent)
        )

        is_three_pose = (
            index_up
            and middle_up
            and ring_up
            and (not pinky_up)
            and (not self.is_dragging)
            and (not self.index_bent)
            and (not self.middle_bent)
        )

        is_four_pose = (
            index_up
            and middle_up
            and ring_up
            and pinky_up
            and thumb_tucked
            and (not self.is_dragging)
            and (not self.index_bent)
            and (not self.middle_bent)
            and (not self.ring_bent)
        )

        is_zoom_pose = (
            index_up
            and (not middle_up)
            and (not ring_up)
            and pinky_up
            and (not self.is_dragging)
            and (not self.index_bent)
        )

        # Update pose timers
        if is_scroll_pose:
            if self.scroll_pose_start == 0.0:
                self.scroll_pose_start = now
        else:
            self.scroll_pose_start = 0.0
            self.scroll_anchor_y = None
            self.scroll_anchor_x = None
            self.scroll_acc = 0.0
            self.scroll_acc_x = 0.0
            self.scroll_axis = None

        if is_thumb_only_pose:
            if self.thumb_pose_start == 0.0:
                self.thumb_pose_start = now
        else:
            self.thumb_pose_start = 0.0
            self.thumb_mode_active = False
            self.volume_anchor_y = None
            self.volume_acc = 0.0
            self.thumb_anchor_angle = None
            self.thumb_wiper_start = 0.0
            self.thumb_wiper_dir = 0
            self.thumb_wiper_latched = False

        if is_back_pose:
            if self.back_pose_start == 0.0:
                self.back_pose_start = now
        else:
            self.back_pose_start = 0.0
            self.back_latched = False

        if is_forward_pose:
            if self.forward_pose_start == 0.0:
                self.forward_pose_start = now
        else:
            self.forward_pose_start = 0.0
            self.forward_latched = False

        if is_pinky_tab_pose:
            if self.tab_pose_start == 0.0:
                self.tab_pose_start = now
        else:
            self.tab_pose_start = 0.0
            self.tab_anchor_x = None
            self.tab_acc = 0.0

        if is_three_pose:
            if self.three_pose_start == 0.0:
                self.three_pose_start = now
        else:
            self.three_pose_start = 0.0
            self.three_latched = False

        if is_four_pose:
            if self.four_pose_start == 0.0:
                self.four_pose_start = now
        else:
            self.four_pose_start = 0.0
            self.four_latched = False

        if is_zoom_pose:
            if self.zoom_pose_start == 0.0:
                self.zoom_pose_start = now
        else:
            self.zoom_pose_start = 0.0
            self.zoom_anchor_y = None

        if is_shaka_pose:
            if self.shaka_pose_start == 0.0:
                self.shaka_pose_start = now
        else:
            self.shaka_pose_start = 0.0
            self.shaka_latched = False

        scroll_active = is_scroll_pose and (now - self.scroll_pose_start >= MODE_HOLD_TIME)
        self.thumb_mode_active = is_thumb_only_pose and (
            now - self.thumb_pose_start >= MODE_HOLD_TIME
        )
        back_active = is_back_pose and (now - self.back_pose_start >= SIDE_BTN_HOLD_TIME)
        forward_active = is_forward_pose and (now - self.forward_pose_start >= SIDE_BTN_HOLD_TIME)
        tab_active = is_pinky_tab_pose and (now - self.tab_pose_start >= MODE_HOLD_TIME)
        three_active = is_three_pose and (now - self.three_pose_start >= THREE_HOLD_TIME)
        four_active = is_four_pose and (now - self.four_pose_start >= FOUR_HOLD_TIME)
        zoom_active = is_zoom_pose and (now - self.zoom_pose_start >= MODE_HOLD_TIME)
        shaka_active = is_shaka_pose and (now - self.shaka_pose_start >= 0.42)

        thumb_delta_deg = 0.0
        if self.thumb_mode_active and self.thumb_anchor_angle is not None:
            thumb_delta_deg = angle_diff_deg(cur_thumb_angle, self.thumb_anchor_angle)

        hand_tag = (
            f"{detected_hand.upper()}" if hand_mode == "AUTO" else f"{detected_hand.upper()}(M)"
        )
        debug_info = (
            f"HAND:{hand_tag} | YLD:{'ON' if auto_yield_enabled else 'OFF'} "
            f"THM:{int(thumb_delta_deg):+d}d F:[{int(index_up)}{int(middle_up)}{int(ring_up)}{int(pinky_up)}]"
        )

        # 3. Active gesture execution (strict priority order)
        if snap_fired:
            status = self.banner_text

        elif is_fist and not self.is_dragging:
            status = "CLUTCH (LOCKED)"
            self.left_confirmed = False
            self.right_latched = True
            self.middle_confirmed = False
            self.filter_x.reset()
            self.filter_y.reset()

        elif scroll_active:
            self.left_confirmed = False
            self.middle_confirmed = False
            self.filter_x.reset()
            self.filter_y.reset()
            cur_x = (lm[8].x + lm[12].x) * 0.5
            cur_y = (lm[8].y + lm[12].y) * 0.5

            if self.scroll_anchor_y is None or self.scroll_anchor_x is None:
                self.scroll_anchor_y = cur_y
                self.scroll_anchor_x = cur_x
                self.scroll_acc = 0.0
                self.scroll_acc_x = 0.0
                self.scroll_axis = None

            offset_y = self.scroll_anchor_y - cur_y
            offset_x = cur_x - self.scroll_anchor_x

            if self.scroll_axis is None:
                if abs(offset_y) > SCROLL_DEADZONE and abs(offset_y) >= abs(offset_x):
                    self.scroll_axis = "V"
                elif abs(offset_x) > SCROLL_H_DEADZONE and abs(offset_x) > abs(offset_y) * 1.2:
                    self.scroll_axis = "H"
            elif self.scroll_axis == "V" and abs(offset_y) <= SCROLL_DEADZONE * 0.85:
                self.scroll_axis = None
                self.scroll_acc = 0.0
            elif self.scroll_axis == "H" and abs(offset_x) <= SCROLL_H_DEADZONE * 0.85:
                self.scroll_axis = None
                self.scroll_acc_x = 0.0

            if self.scroll_axis == "V":
                mag = abs(offset_y) - SCROLL_DEADZONE
                sign = 1.0 if offset_y > 0 else -1.0
                if invert_scroll:
                    sign = -sign
                rate = (mag * 130.0 + (mag**2) * 700.0) * scroll_speed_mult
                self.scroll_acc += sign * rate * dt
                steps = int(self.scroll_acc)
                if steps != 0:
                    self.mouse.scroll(0, steps)
                    self.scroll_acc -= steps
                status = "SCROLL UP" if sign > 0 else "SCROLL DOWN"
                overlays.append(
                    {
                        "kind": "gauge",
                        "anchor_y": self.scroll_anchor_y,
                        "cur_y": cur_y,
                        "deadzone": SCROLL_DEADZONE,
                        "color": (248, 189, 56),
                        "label_up": "UP",
                        "label_down": "DOWN",
                    }
                )
            elif self.scroll_axis == "H":
                mag = abs(offset_x) - SCROLL_H_DEADZONE
                sign = 1.0 if offset_x > 0 else -1.0
                if invert_scroll:
                    sign = -sign
                rate = (mag * 90.0 + (mag**2) * 450.0) * scroll_speed_mult
                self.scroll_acc_x += sign * rate * dt
                steps = int(self.scroll_acc_x)
                if steps != 0:
                    self.mouse.scroll(steps, 0)
                    self.scroll_acc_x -= steps
                status = "SCROLL RIGHT ->" if sign > 0 else "<- SCROLL LEFT"
                overlays.append(
                    {
                        "kind": "horiz_gauge",
                        "anchor_x": self.scroll_anchor_x,
                        "cur_x": cur_x,
                        "deadzone": SCROLL_H_DEADZONE,
                        "color": (66, 186, 245),
                        "label_left": "LEFT",
                        "label_right": "RIGHT",
                    }
                )
            else:
                self.scroll_acc = 0.0
                self.scroll_acc_x = 0.0
                status = "SCROLL (V/H HOLD)"
                overlays.append(
                    {
                        "kind": "gauge",
                        "anchor_y": self.scroll_anchor_y,
                        "cur_y": cur_y,
                        "deadzone": SCROLL_DEADZONE,
                        "color": (248, 189, 56),
                        "label_up": "UP",
                        "label_down": "DOWN",
                    }
                )
                overlays.append(
                    {
                        "kind": "horiz_gauge",
                        "anchor_x": self.scroll_anchor_x,
                        "cur_x": cur_x,
                        "deadzone": SCROLL_H_DEADZONE,
                        "color": (66, 186, 245),
                        "label_left": "LEFT",
                        "label_right": "RIGHT",
                    }
                )

        elif self.thumb_mode_active:
            self.left_confirmed = False
            self.right_latched = True
            self.middle_confirmed = False
            self.filter_x.reset()
            self.filter_y.reset()
            cur_y = lm[4].y

            if self.volume_anchor_y is None or self.thumb_anchor_angle is None:
                self.volume_anchor_y = cur_y
                self.volume_acc = 0.0
                self.thumb_anchor_angle = cur_thumb_angle
                thumb_delta_deg = 0.0

            if abs(thumb_delta_deg) <= THUMB_WIPER_RESET_DEG:
                self.thumb_wiper_latched = False
                self.thumb_wiper_start = 0.0
                self.thumb_wiper_dir = 0

            if thumb_wiper_enabled and abs(thumb_delta_deg) >= THUMB_WIPER_PRE_DEG:
                self.volume_acc = 0.0
                self.volume_anchor_y = cur_y

                if abs(thumb_delta_deg) >= THUMB_WIPER_TRIGGER_DEG:
                    cur_dir = 1 if thumb_delta_deg > 0 else -1
                    if cur_dir != self.thumb_wiper_dir:
                        self.thumb_wiper_dir = cur_dir
                        self.thumb_wiper_start = now

                    if (
                        not self.thumb_wiper_latched
                        and (now - self.thumb_wiper_start >= THUMB_WIPER_CONFIRM)
                        and (now - self.last_thumb_wiper_time >= THUMB_WIPER_COOLDOWN)
                    ):
                        forward = self.thumb_wiper_dir > 0
                        send_alt_tab(forward=forward)
                        self.thumb_wiper_latched = True
                        self.last_thumb_wiper_time = now
                        msg = "THUMB -> ALT+TAB" if forward else "THUMB -> ALT+SHIFT+TAB"
                        self.set_banner(msg, now + 0.9)
                    status = (
                        "ALT+TAB DONE (CENTER THUMB)"
                        if self.thumb_wiper_latched
                        else "THUMB ALT+TAB"
                    )
                else:
                    self.thumb_wiper_start = 0.0
                    self.thumb_wiper_dir = 0
                    status = "THUMB WIPER READY..."

                overlays.append(
                    {
                        "kind": "thumb_wiper",
                        "anchor_angle": self.thumb_anchor_angle,
                        "delta_deg": thumb_delta_deg,
                        "latched": self.thumb_wiper_latched,
                    }
                )
            else:
                self.thumb_wiper_start = 0.0
                self.thumb_wiper_dir = 0
                offset = self.volume_anchor_y - cur_y
                if abs(offset) > VOLUME_DEADZONE:
                    mag = abs(offset) - VOLUME_DEADZONE
                    sign = 1.0 if offset > 0 else -1.0
                    rate = mag * 45.0 + (mag**2) * 260.0
                    self.volume_acc += sign * rate * dt
                    steps = int(self.volume_acc)
                    if steps != 0:
                        vk = VK_VOLUME_UP if steps > 0 else VK_VOLUME_DOWN
                        for _ in range(min(abs(steps), 3)):
                            send_media_key(vk)
                        self.volume_acc -= steps
                    status = "VOLUME UP (+)" if sign > 0 else "VOLUME DOWN (-)"
                else:
                    self.volume_acc = 0.0
                    status = "THUMB (VOL / ALT+TAB)"

                overlays.append(
                    {
                        "kind": "gauge",
                        "anchor_y": self.volume_anchor_y,
                        "cur_y": cur_y,
                        "deadzone": VOLUME_DEADZONE,
                        "color": (80, 220, 120),
                        "label_up": "VOL +",
                        "label_down": "VOL -",
                    }
                )

        elif back_active:
            self.left_confirmed = False
            self.right_latched = True
            self.middle_confirmed = False
            self.filter_x.reset()
            self.filter_y.reset()
            if (not self.back_latched) and (now - self.last_back_time >= SIDE_BTN_COOLDOWN):
                send_mouse_xbutton(XBUTTON1)
                self.back_latched = True
                self.last_back_time = now
                self.freeze_until = now + 0.25
                self.set_banner("THUMB+IDX -> BACK", now + 1.0)
            status = "MOUSE BACK (X1)"

        elif forward_active:
            self.left_confirmed = False
            self.right_latched = True
            self.middle_confirmed = False
            self.filter_x.reset()
            self.filter_y.reset()
            if (not self.forward_latched) and (now - self.last_forward_time >= SIDE_BTN_COOLDOWN):
                send_mouse_xbutton(XBUTTON2)
                self.forward_latched = True
                self.last_forward_time = now
                self.freeze_until = now + 0.25
                self.set_banner("RING+PINKY -> FORWARD", now + 1.0)
            status = "MOUSE FORWARD (X2)"

        elif tab_active:
            self.left_confirmed = False
            self.right_latched = True
            self.middle_confirmed = False
            self.filter_x.reset()
            self.filter_y.reset()
            cur_x = lm[20].x
            if self.tab_anchor_x is None:
                self.tab_anchor_x = cur_x
                self.tab_acc = 0.0

            offset = cur_x - self.tab_anchor_x
            if abs(offset) > TAB_DEADZONE:
                mag = abs(offset) - TAB_DEADZONE
                sign = 1.0 if offset > 0 else -1.0
                rate = mag * 14.0 + (mag**2) * 55.0
                self.tab_acc += sign * rate * dt
                steps = int(self.tab_acc)
                if steps != 0:
                    forward = steps > 0
                    for _ in range(min(abs(steps), 2)):
                        send_tab_switch(forward=forward)
                    self.tab_acc -= steps
                status = "NEXT TAB ->" if sign > 0 else "<- PREV TAB"
            else:
                self.tab_acc = 0.0
                status = "TAB CONTROL (HOLD)"

            overlays.append(
                {
                    "kind": "horiz_gauge",
                    "anchor_x": self.tab_anchor_x,
                    "cur_x": cur_x,
                    "deadzone": TAB_DEADZONE,
                    "color": (248, 189, 56),
                    "label_left": "PREV",
                    "label_right": "NEXT",
                }
            )

        elif three_active:
            self.left_confirmed = False
            self.right_latched = True
            self.middle_confirmed = False
            self.filter_x.reset()
            self.filter_y.reset()
            if (not self.three_latched) and (now - self.last_three_time >= THREE_COOLDOWN):
                send_win_combo(VK_D)
                self.three_latched = True
                self.last_three_time = now
                self.freeze_until = now + 0.35
                self.set_banner("3 -> SHOW DESKTOP (WIN+D)", now + 1.3)
            status = "DESKTOP (WIN+D)"

        elif four_active:
            self.left_confirmed = False
            self.right_latched = True
            self.middle_confirmed = False
            self.filter_x.reset()
            self.filter_y.reset()
            if (not self.four_latched) and (now - self.last_four_time >= FOUR_COOLDOWN):
                send_win_combo(VK_TAB)
                self.four_latched = True
                self.last_four_time = now
                self.freeze_until = now + 0.35
                self.set_banner("4 -> ALL TABS (WIN+TAB)", now + 1.3)
            status = "TASK VIEW (WIN+TAB)"

        elif zoom_active:
            self.left_confirmed = False
            self.middle_confirmed = False
            self.filter_x.reset()
            self.filter_y.reset()
            cur_y = lm[5].y
            if self.zoom_anchor_y is None:
                self.zoom_anchor_y = cur_y

            offset = self.zoom_anchor_y - cur_y
            if abs(offset) > ZOOM_DEADZONE:
                mag = abs(offset) - ZOOM_DEADZONE
                step = 1 if offset > 0 else -1
                zoom_interval = max(0.14, 0.42 - mag * 2.2)
                status = "ZOOM IN (+)" if step > 0 else "ZOOM OUT (-)"

                if now - self.last_zoom_time >= zoom_interval:
                    self.last_zoom_time = now
                    with self.keyboard.pressed(Key.ctrl_l):
                        time.sleep(0.008)
                        self.mouse.scroll(0, step)
                        time.sleep(0.008)
            else:
                status = "ZOOM (HOLD)"

            overlays.append(
                {
                    "kind": "gauge",
                    "anchor_y": self.zoom_anchor_y,
                    "cur_y": cur_y,
                    "deadzone": ZOOM_DEADZONE,
                    "color": (66, 186, 245),
                    "label_up": "IN +",
                    "label_down": "OUT -",
                }
            )

        elif shaka_active:
            self.left_confirmed = False
            self.middle_confirmed = False
            self.filter_x.reset()
            self.filter_y.reset()
            if not self.shaka_latched:
                send_media_key(VK_MEDIA_PLAY_PAUSE)
                self.shaka_latched = True
                self.set_banner("PLAY / PAUSE MEDIA", now + 1.2)
            status = "PLAY/PAUSE"

        elif is_back_pose:
            status = "HOLD -> MOUSE BACK..."
            overlays.append(
                {
                    "kind": "hold_bar",
                    "progress": (now - self.back_pose_start) / SIDE_BTN_HOLD_TIME,
                    "label": "<- MOUSE BACK",
                    "color": (80, 220, 120),
                }
            )

        elif is_forward_pose:
            status = "HOLD -> MOUSE FORWARD..."
            overlays.append(
                {
                    "kind": "hold_bar",
                    "progress": (now - self.forward_pose_start) / SIDE_BTN_HOLD_TIME,
                    "label": "MOUSE FORWARD ->",
                    "color": (80, 220, 120),
                }
            )

        elif is_three_pose:
            status = "HOLD 3 -> DESKTOP..."
            overlays.append(
                {
                    "kind": "hold_bar",
                    "progress": (now - self.three_pose_start) / THREE_HOLD_TIME,
                    "label": "3 -> WIN + D",
                    "color": (66, 186, 245),
                }
            )

        elif is_four_pose:
            status = "HOLD 4 -> ALL TABS..."
            overlays.append(
                {
                    "kind": "hold_bar",
                    "progress": (now - self.four_pose_start) / FOUR_HOLD_TIME,
                    "label": "4 -> WIN + TAB",
                    "color": (248, 189, 56),
                }
            )

        elif (
            is_scroll_pose
            or is_thumb_only_pose
            or is_pinky_tab_pose
            or is_zoom_pose
            or is_shaka_pose
        ):
            status = "PREPARING..."

        else:
            if lc_bent and (not rc_bent) and (not self.ring_bent) and (not self.snap_armed):
                if (not self.left_confirmed) and (now - lc_start >= BEND_DEBOUNCE):
                    self.left_confirmed = True
                    self.freeze_until = now + 0.14
                elif (
                    self.left_confirmed
                    and (not self.is_dragging)
                    and (now - lc_start >= DRAG_HOLD_TIME)
                ):
                    self.mouse.press(Button.left)
                    self.is_dragging = True

            if (
                rc_bent
                and (not lc_bent)
                and (not self.ring_bent)
                and (not self.is_dragging)
                and (not self.snap_armed)
            ):
                if (not self.right_latched) and (now - rc_start >= BEND_DEBOUNCE):
                    if now - self.last_right_time >= RIGHT_COOLDOWN:
                        self.right_latched = True
                        self.last_right_time = now
                        self.freeze_until = now + 0.14
                        self.mouse.click(Button.right, 1)
                        status = "RIGHT CLICK"

            if (
                self.ring_bent
                and (not lc_bent)
                and (not rc_bent)
                and index_up
                and middle_up
                and pinky_up
                and (not self.is_dragging)
                and (not self.snap_armed)
            ):
                if (not self.middle_confirmed) and (now - self.ring_bend_start >= BEND_DEBOUNCE):
                    self.middle_confirmed = True
                    self.freeze_until = now + 0.14
            elif not pinky_up:
                self.middle_confirmed = False

            if self.is_dragging:
                status = "DRAGGING"
            elif self.left_confirmed:
                status = f"{lc_name} BENT (L-HOLD)"
            elif self.middle_confirmed:
                status = "RING BENT (MIDDLE CLICK)"
            elif status not in ("LEFT CLICK", "RIGHT CLICK", "MIDDLE CLICK", "DROP"):
                status = "MOVE (1E)"

            if now >= self.freeze_until:
                anchor = lm[9]
                nx = float(
                    np.clip((anchor.x - margin_x) / max(1.0 - 2.0 * margin_x, 0.1), 0.0, 1.0)
                )
                ny = float(
                    np.clip((anchor.y - margin_y) / max(1.0 - 2.0 * margin_y, 0.1), 0.0, 1.0)
                )

                fx = float(np.clip(self.filter_x.filter(nx, now), 0.0, 1.0))
                fy = float(np.clip(self.filter_y.filter(ny, now), 0.0, 1.0))

                ix = int(round(fx * (self.screen_w - 1)))
                iy = int(round(fy * (self.screen_h - 1)))
                cursor_target = (ix, iy)

        banner_active = now < self.banner_until
        if banner_active:
            status = self.banner_text

        # Build HUD keypoint colors
        if detected_hand == "Right":
            idx_color = (0, 0, 255) if self.index_bent else (0, 255, 0)
            mid_color = (0, 0, 255) if self.middle_bent else (255, 0, 255)
        else:
            idx_color = (0, 0, 255) if self.index_bent else (255, 0, 255)
            mid_color = (0, 0, 255) if self.middle_bent else (0, 255, 0)

        ring_color = (0, 0, 255) if self.ring_bent else (255, 160, 80)

        if self.thumb_mode_active:
            thumb_color = (
                (248, 189, 56) if abs(thumb_delta_deg) >= THUMB_WIPER_PRE_DEG else (80, 220, 120)
            )
        elif thumb_tucked:
            thumb_color = (66, 186, 245)
        else:
            thumb_color = (0, 255, 255)

        pinky_color = (80, 220, 120) if (tab_active or forward_active) else (248, 189, 56)

        keypoint_colors = [
            (4, thumb_color),
            (9, (66, 186, 245)),
            (8, idx_color),
            (12, mid_color),
            (16, ring_color),
            (20, pinky_color),
        ]

        return GestureResult(
            status=status,
            debug_info=debug_info,
            cursor_target=cursor_target,
            overlays=overlays,
            keypoint_colors=keypoint_colors,
            banner_active=banner_active,
        )