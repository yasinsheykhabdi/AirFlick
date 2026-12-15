import math
from typing import Any

import cv2
import numpy as np


def draw_gauge(
    frame: np.ndarray,
    w: int,
    h: int,
    anchor_y: float,
    cur_y: float,
    deadzone: float,
    color: tuple[int, int, int],
    label_up: str,
    label_down: str,
) -> None:
    gx = w - 42
    top_y = max(70, int((anchor_y - 0.18) * h))
    bot_y = min(h - 20, int((anchor_y + 0.18) * h))
    mid_y = int(np.clip(anchor_y * h, top_y, bot_y))
    dz_top = int(np.clip((anchor_y - deadzone) * h, top_y, bot_y))
    dz_bot = int(np.clip((anchor_y + deadzone) * h, top_y, bot_y))
    dot_y = int(np.clip(cur_y * h, top_y, bot_y))

    cv2.line(frame, (gx, top_y), (gx, bot_y), (70, 80, 95), 6)
    cv2.line(frame, (gx, dz_top), (gx, dz_bot), (130, 145, 165), 8)
    cv2.line(frame, (gx - 12, mid_y), (gx + 12, mid_y), (255, 255, 255), 2)
    cv2.circle(frame, (gx, dot_y), 9, color, -1)

    cv2.putText(frame, label_up, (gx - 38, top_y - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)
    cv2.putText(frame, label_down, (gx - 38, bot_y + 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)


def draw_horiz_gauge(
    frame: np.ndarray,
    w: int,
    h: int,
    anchor_x: float,
    cur_x: float,
    deadzone: float,
    color: tuple[int, int, int],
    label_left: str,
    label_right: str,
) -> None:
    gy = h - 34
    left_x = max(55, int((anchor_x - 0.18) * w))
    right_x = min(w - 55, int((anchor_x + 0.18) * w))
    mid_x = int(np.clip(anchor_x * w, left_x, right_x))
    dz_left = int(np.clip((anchor_x - deadzone) * w, left_x, right_x))
    dz_right = int(np.clip((anchor_x + deadzone) * w, left_x, right_x))
    dot_x = int(np.clip(cur_x * w, left_x, right_x))

    cv2.line(frame, (left_x, gy), (right_x, gy), (70, 80, 95), 6)
    cv2.line(frame, (dz_left, gy), (dz_right, gy), (130, 145, 165), 8)
    cv2.line(frame, (mid_x, gy - 12), (mid_x, gy + 12), (255, 255, 255), 2)
    cv2.circle(frame, (dot_x, gy), 9, color, -1)

    cv2.putText(
        frame,
        label_left,
        (max(8, left_x - 46), gy + 5),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        color,
        1,
    )
    cv2.putText(
        frame,
        label_right,
        (min(w - 48, right_x + 8), gy + 5),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        color,
        1,
    )


def draw_hold_bar(
    frame: np.ndarray,
    w: int,
    progress: float,
    label: str,
    fill_color: tuple[int, int, int] = (66, 186, 245),
) -> None:
    bar_w = 180
    x1 = (w - bar_w) // 2
    y1 = 68
    fill_w = int(bar_w * np.clip(progress, 0.0, 1.0))
    cv2.rectangle(frame, (x1, y1), (x1 + bar_w, y1 + 14), (40, 50, 65), -1)
    cv2.rectangle(frame, (x1, y1), (x1 + fill_w, y1 + 14), fill_color, -1)
    cv2.rectangle(frame, (x1, y1), (x1 + bar_w, y1 + 14), (248, 189, 56), 1)
    cv2.putText(frame, label, (x1 + 12, y1 + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.48, fill_color, 1)


def draw_thumb_wiper_arc(
    frame: np.ndarray,
    w: int,
    h: int,
    lm: Any,
    anchor_angle: float,
    delta_deg: float,
    latched: bool,
) -> None:
    bx, by = int(lm[1].x * w), int(lm[1].y * h)
    tx, ty = int(lm[4].x * w), int(lm[4].y * h)
    radius = max(48, int(math.hypot(tx - bx, ty - by) * 1.15))

    cv2.ellipse(frame, (bx, by), (radius, radius), -90.0 + anchor_angle, -42, 42, (90, 105, 125), 2)

    rad = math.radians(anchor_angle)
    rx = int(bx + radius * math.sin(rad))
    ry = int(by - radius * math.cos(rad))
    cv2.line(frame, (bx, by), (rx, ry), (160, 175, 195), 1)

    color = (80, 220, 120) if latched else (248, 189, 56)
    cv2.line(frame, (bx, by), (tx, ty), color, 3)
    cv2.putText(
        frame,
        f"ALT+TAB {int(delta_deg):+d}d",
        (max(8, bx - 45), min(h - 12, by + 26)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        color,
        2,
    )


def draw_overlays(frame: np.ndarray, overlays: list[dict[str, Any]], lm: Any | None) -> None:
    h, w, _ = frame.shape
    for item in overlays:
        kind = item["kind"]
        if kind == "gauge":
            draw_gauge(
                frame,
                w,
                h,
                item["anchor_y"],
                item["cur_y"],
                item["deadzone"],
                item["color"],
                item["label_up"],
                item["label_down"],
            )
        elif kind == "horiz_gauge":
            draw_horiz_gauge(
                frame,
                w,
                h,
                item["anchor_x"],
                item["cur_x"],
                item["deadzone"],
                item["color"],
                item["label_left"],
                item["label_right"],
            )
        elif kind == "hold_bar":
            draw_hold_bar(frame, w, item["progress"], item["label"], item["color"])
        elif kind == "thumb_wiper" and lm is not None:
            draw_thumb_wiper_arc(
                frame,
                w,
                h,
                lm,
                item["anchor_angle"],
                item["delta_deg"],
                item["latched"],
            )


def draw_hand_keypoints(
    frame: np.ndarray,
    lm: Any,
    keypoint_colors: list[tuple[int, tuple[int, int, int]]],
) -> None:
    h, w, _ = frame.shape
    for idx, color in keypoint_colors:
        cx, cy = int(lm[idx].x * w), int(lm[idx].y * h)
        cv2.circle(frame, (cx, cy), 7, color, -1)


def draw_hud_frame(
    frame: np.ndarray,
    margin_x: float,
    margin_y: float,
    status: str,
    debug_info: str,
    fps: float,
    yielding_to_mouse: bool,
    banner_active: bool,
) -> None:
    h, w, _ = frame.shape
    x1, y1 = int(margin_x * w), int(margin_y * h)
    x2, y2 = int((1.0 - margin_x) * w), int((1.0 - margin_y) * h)
    box_color = (120, 130, 145) if yielding_to_mouse else (248, 189, 56)
    cv2.rectangle(frame, (x1, y1), (x2, y2), box_color, 2)
    cv2.rectangle(frame, (0, 0), (w, 58), (31, 19, 13), -1)

    if yielding_to_mouse:
        banner_color = (80, 220, 120)
    elif banner_active:
        banner_color = (66, 186, 245)
    else:
        banner_color = (248, 189, 56)

    cv2.putText(
        frame,
        f"MODE: {status} | FPS: {int(fps)}",
        (12, 24),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.63,
        banner_color,
        2,
    )
    cv2.putText(
        frame,
        debug_info,
        (12, 48),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (210, 225, 240),
        1,
    )

CHEAT_SHEET_ROWS: list[tuple[str, str]] = [
("Open Palm", "Move cursor (1-Euro Filter)"),
("Bend Index / Mid", "Left Click (hold 0.3s to Drag)"),
("Bend Mid / Index", "Right Click (auto-flips per hand)"),
("Bend Ring Finger", "Middle Click"),
("Index + Middle", "Vertical / Horizontal Scroll"),
("Thumb + Index", "Mouse Back (XButton1)"),
("Ring + Pinky", "Mouse Forward (XButton2)"),
("Thumb Only", "Up/Down: Volume | Tilt: Alt+Tab"),
("Pinky Only", "Left/Right: Switch Browser Tabs"),
("Index + Pinky", "Zoom In / Out (Ctrl + Scroll)"),
("Shaka (Thumb+Pinky)", "Play / Pause Media"),
("3 Fingers / 4 Fingers", "Win+D (Desktop) / Win+Tab"),
("Snap (Thumb+Mid)", "Lock PC (Win+L)"),
("Fist", "Clutch / Pause Cursor"),
]


def draw_cheat_sheet(frame: np.ndarray) -> None:
    """Render a translucent dark quick-reference gesture guide over the preview."""
    h, w, _ = frame.shape
    overlay = frame.copy()
    pad_x, pad_y = 22, 64
    cv2.rectangle(overlay, (pad_x, pad_y), (w - pad_x, h - 18), (20, 24, 34), -1)
    cv2.addWeighted(overlay, 0.86, frame, 0.14, 0.0, frame)
    cv2.rectangle(frame, (pad_x, pad_y), (w - pad_x, h - 18), (248, 189, 56), 1)

    cv2.putText(
        frame,
        "AIRFLICK GESTURE CHEAT SHEET  (Press G to close)",
        (pad_x + 14, pad_y + 24),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.52,
        (248, 189, 56),
        1,
    )
    cv2.line(frame, (pad_x + 12, pad_y + 34), (w - pad_x - 12, pad_y + 34), (65, 80, 100), 1)

    y = pad_y + 56
    step = 24
    for gesture, action in CHEAT_SHEET_ROWS:
        if y > h - 32:
            break
        cv2.putText(
            frame,
            gesture,
            (pad_x + 16, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.44,
            (66, 186, 245),
            1,
        )
        cv2.putText(
            frame,
            action,
            (pad_x + 215, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.44,
            (230, 238, 246),
            1,
        )
        y += step