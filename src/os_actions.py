import ctypes
import math
import time

# Windows virtual-key & mouse event constants
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
MOUSEEVENTF_XDOWN = 0x0080
MOUSEEVENTF_XUP = 0x0100
XBUTTON1 = 0x0001  # Back
XBUTTON2 = 0x0002  # Forward

VK_TAB = 0x09
VK_D = 0x44
VK_LWIN = 0x5B
VK_LSHIFT = 0xA0
VK_LCONTROL = 0xA2
VK_LMENU = 0xA4
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_PLAY_PAUSE = 0xB3

# Auto-Yield thresholds for physical mouse/touchpad detection
AUTO_YIELD_MOVE_PX = 18.0
AUTO_YIELD_EXTEND_PX = 5.0
AUTO_YIELD_DURATION = 2.0

USER32 = ctypes.windll.user32 if hasattr(ctypes, "windll") else None


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def init_dpi_awareness() -> None:
    """Enable per-monitor DPI awareness on Windows for accurate cursor mapping."""
    if not hasattr(ctypes, "windll"):
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def get_screen_size() -> tuple[int, int]:
    if USER32 is None:
        return 1920, 1080
    return int(USER32.GetSystemMetrics(0)), int(USER32.GetSystemMetrics(1))


def get_cursor_pos() -> tuple[int, int]:
    if USER32 is None:
        return 0, 0
    pt = POINT()
    USER32.GetCursorPos(ctypes.byref(pt))
    return int(pt.x), int(pt.y)


def set_cursor_pos(x: int, y: int) -> None:
    if USER32 is not None:
        USER32.SetCursorPos(int(x), int(y))


def lock_workstation() -> None:
    if USER32 is not None:
        USER32.LockWorkStation()


def send_media_key(vk: int) -> None:
    if USER32 is None:
        return
    USER32.keybd_event(vk, 0, 0, 0)
    USER32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)


def send_mouse_xbutton(xbutton: int) -> None:
    if USER32 is None:
        return
    USER32.mouse_event(MOUSEEVENTF_XDOWN, 0, 0, xbutton, 0)
    time.sleep(0.02)
    USER32.mouse_event(MOUSEEVENTF_XUP, 0, 0, xbutton, 0)


def send_win_combo(vk_key: int) -> None:
    if USER32 is None:
        return
    USER32.keybd_event(VK_LWIN, 0, KEYEVENTF_EXTENDEDKEY, 0)
    USER32.keybd_event(vk_key, 0, 0, 0)
    time.sleep(0.035)
    USER32.keybd_event(vk_key, 0, KEYEVENTF_KEYUP, 0)
    USER32.keybd_event(VK_LWIN, 0, KEYEVENTF_KEYUP | KEYEVENTF_EXTENDEDKEY, 0)


def send_alt_tab(forward: bool = True) -> None:
    if USER32 is None:
        return
    USER32.keybd_event(VK_LMENU, 0, 0, 0)
    if not forward:
        USER32.keybd_event(VK_LSHIFT, 0, 0, 0)
    USER32.keybd_event(VK_TAB, 0, 0, 0)
    time.sleep(0.03)
    USER32.keybd_event(VK_TAB, 0, KEYEVENTF_KEYUP, 0)
    if not forward:
        USER32.keybd_event(VK_LSHIFT, 0, KEYEVENTF_KEYUP, 0)
    USER32.keybd_event(VK_LMENU, 0, KEYEVENTF_KEYUP, 0)


def send_tab_switch(forward: bool = True) -> None:
    if USER32 is None:
        return
    USER32.keybd_event(VK_LCONTROL, 0, 0, 0)
    if not forward:
        USER32.keybd_event(VK_LSHIFT, 0, 0, 0)
    USER32.keybd_event(VK_TAB, 0, 0, 0)
    time.sleep(0.025)
    USER32.keybd_event(VK_TAB, 0, KEYEVENTF_KEYUP, 0)
    if not forward:
        USER32.keybd_event(VK_LSHIFT, 0, KEYEVENTF_KEYUP, 0)
    USER32.keybd_event(VK_LCONTROL, 0, KEYEVENTF_KEYUP, 0)


class AutoYieldController:
    """Detects physical mouse/touchpad movement and temporarily yields hand control."""

    def __init__(self) -> None:
        self.expected_pos: tuple[int, int] = get_cursor_pos()
        self.yield_until: float = 0.0

    def sync(self, clear_timer: bool = False) -> None:
        if clear_timer:
            self.yield_until = 0.0
        self.expected_pos = get_cursor_pos()

    def update(self, now: float, enabled: bool, paused: bool) -> tuple[bool, bool, float]:
        """Return (is_yielding, just_triggered, remaining_seconds)."""
        cur_pos = get_cursor_pos()
        just_triggered = False

        if enabled and not paused:
            ext_move = math.hypot(
                cur_pos[0] - self.expected_pos[0],
                cur_pos[1] - self.expected_pos[1],
            )
            if now < self.yield_until:
                if ext_move >= AUTO_YIELD_EXTEND_PX:
                    self.yield_until = now + AUTO_YIELD_DURATION
                    self.expected_pos = cur_pos
            elif ext_move >= AUTO_YIELD_MOVE_PX:
                self.yield_until = now + AUTO_YIELD_DURATION
                self.expected_pos = cur_pos
                just_triggered = True
        else:
            self.expected_pos = cur_pos

        is_yielding = enabled and (now < self.yield_until)
        remaining = max(0.0, self.yield_until - now) if is_yielding else 0.0
        return is_yielding, just_triggered, remaining

    def move_cursor(self, ix: int, iy: int) -> None:
        if (ix, iy) != self.expected_pos:
            set_cursor_pos(ix, iy)
            self.expected_pos = get_cursor_pos()