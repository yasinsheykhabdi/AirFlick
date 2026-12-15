import ctypes
import math
import os
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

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

# Virtual screen system metrics
SM_CXSCREEN = 0
SM_CYSCREEN = 1
SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79
MONITORINFOF_PRIMARY = 1

# Auto-Yield thresholds for physical mouse/touchpad detection
AUTO_YIELD_MOVE_PX = 18.0
AUTO_YIELD_EXTEND_PX = 5.0
AUTO_YIELD_DURATION = 2.0

ERROR_ALREADY_EXISTS = 183
MB_OK = 0x00000000
MB_ICONINFORMATION = 0x00000040

USER32 = ctypes.windll.user32 if hasattr(ctypes, "windll") else None
KERNEL32 = ctypes.windll.kernel32 if hasattr(ctypes, "windll") else None


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


@dataclass(frozen=True)
class MonitorInfo:
    """Bounding box and metadata for a Windows display monitor."""

    index: int
    x: int
    y: int
    width: int
    height: int
    is_primary: bool

    @property
    def label(self) -> str:
        tag = " (Primary)" if self.is_primary else ""
        return f"Monitor {self.index + 1}: {self.width}x{self.height}{tag}"


class SingleInstanceLock:
    """Prevents multiple AirFlick instances from conflicting over the webcam."""

    def __init__(self, name: str = "AirFlickSingleInstanceMutex") -> None:
        self.name = f"Local\\{name}"
        self._handle: int | None = None

    def acquire(self) -> bool:
        if KERNEL32 is None:
            return True
        handle = KERNEL32.CreateMutexW(None, False, self.name)
        if not handle:
            return True
        if KERNEL32.GetLastError() == ERROR_ALREADY_EXISTS:
            KERNEL32.CloseHandle(handle)
            return False
        self._handle = int(handle)
        return True

    def release(self) -> None:
        if KERNEL32 is not None and self._handle is not None:
            KERNEL32.CloseHandle(self._handle)
            self._handle = None


def show_info_dialog(title: str, message: str) -> None:
    if USER32 is not None:
        USER32.MessageBoxW(0, message, title, MB_OK | MB_ICONINFORMATION)
    else:
        print(f"{title}: {message}")


def open_folder_in_explorer(path: str) -> None:
    if sys.platform != "win32":
        return
    from src.config import get_app_data_dir

    allowed_root = get_app_data_dir().resolve()
    target = Path(path).resolve()
    if target.is_dir() and (target == allowed_root or allowed_root in target.parents):
        os.startfile(str(target))


def play_feedback_beep(kind: str = "toggle") -> None:
    """Play a very subtle, non-blocking audio cue on state changes."""
    if sys.platform != "win32":
        return

    tones: dict[str, tuple[int, int]] = {
        "pause": (440, 70),
        "resume": (740, 70),
        "toggle": (620, 45),
        "reset": (520, 90),
    }
    freq, duration = tones.get(kind, (620, 45))

    def _beep() -> None:
        try:
            import winsound

            winsound.Beep(freq, duration)
        except Exception:
            pass

    threading.Thread(target=_beep, daemon=True).start()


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
    return int(USER32.GetSystemMetrics(SM_CXSCREEN)), int(USER32.GetSystemMetrics(SM_CYSCREEN))


def get_virtual_screen_bounds() -> tuple[int, int, int, int]:
    """Return (x, y, width, height) covering all connected monitors."""
    if USER32 is None:
        return 0, 0, 1920, 1080
    vx = int(USER32.GetSystemMetrics(SM_XVIRTUALSCREEN))
    vy = int(USER32.GetSystemMetrics(SM_YVIRTUALSCREEN))
    vw = int(USER32.GetSystemMetrics(SM_CXVIRTUALSCREEN))
    vh = int(USER32.GetSystemMetrics(SM_CYVIRTUALSCREEN))
    if vw <= 0 or vh <= 0:
        w, h = get_screen_size()
        return 0, 0, w, h
    return vx, vy, vw, vh


def get_monitors() -> list[MonitorInfo]:
    """Enumerate all active Windows monitors safely on 64-bit systems."""
    if USER32 is None:
        return [MonitorInfo(0, 0, 0, 1920, 1080, True)]

    from ctypes import wintypes

    class MONITORINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork", wintypes.RECT),
            ("dwFlags", wintypes.DWORD),
        ]

    monitor_enum_proc = ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HMONITOR,
        wintypes.HDC,
        ctypes.POINTER(wintypes.RECT),
        wintypes.LPARAM,
    )

    raw_monitors: list[tuple[int, int, int, int, bool]] = []

    def _callback(
        hmonitor: int,
        _hdc: int,
        _lprect: object,
        _lparam: int,
    ) -> bool:
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        USER32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
        USER32.GetMonitorInfoW.restype = wintypes.BOOL
        if USER32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            r = info.rcMonitor
            w = int(r.right - r.left)
            h = int(r.bottom - r.top)
            is_primary = bool(info.dwFlags & MONITORINFOF_PRIMARY)
            raw_monitors.append((int(r.left), int(r.top), w, h, is_primary))
        return True

    USER32.EnumDisplayMonitors.argtypes = [
        wintypes.HDC,
        ctypes.POINTER(wintypes.RECT),
        monitor_enum_proc,
        wintypes.LPARAM,
    ]
    USER32.EnumDisplayMonitors.restype = wintypes.BOOL
    USER32.EnumDisplayMonitors(None, None, monitor_enum_proc(_callback), 0)

    if not raw_monitors:
        w, h = get_screen_size()
        return [MonitorInfo(0, 0, 0, w, h, True)]

    # Place primary monitor first, then sort others left-to-right
    raw_monitors.sort(key=lambda m: (not m[4], m[0], m[1]))
    return [
        MonitorInfo(i, x, y, w, h, primary)
        for i, (x, y, w, h, primary) in enumerate(raw_monitors)
    ]


def get_target_screen_bounds(monitor_mode: str = "PRIMARY") -> tuple[int, int, int, int]:
    """Resolve monitor_mode ('PRIMARY', 'ALL', or '0', '1', ...) to (x, y, width, height)."""
    mode = str(monitor_mode).upper()
    if mode == "ALL":
        return get_virtual_screen_bounds()

    monitors = get_monitors()
    if mode == "PRIMARY":
        for mon in monitors:
            if mon.is_primary:
                return mon.x, mon.y, mon.width, mon.height
        m = monitors[0]
        return m.x, m.y, m.width, m.height

    if mode.isdigit():
        idx = int(mode)
        if 0 <= idx < len(monitors):
            m = monitors[idx]
            return m.x, m.y, m.width, m.height

    # Fallback safely to primary if a secondary monitor was disconnected
    m = monitors[0]
    return m.x, m.y, m.width, m.height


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