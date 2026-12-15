import threading

import pystray
from PIL import Image, ImageDraw
from pystray import Menu, MenuItem

from src.config import PROJECT_ROOT, get_app_data_dir
from src.os_actions import open_folder_in_explorer
from src.tracker import AirFlickTracker


def _load_or_build_icon(paused: bool = False) -> Image.Image:
    """Load assets/icon.png or assets/icon.ico if available, else render a crisp fallback icon."""
    if not paused:
        for filename in ("icon.ico", "icon.png"):
            path = PROJECT_ROOT / "assets" / filename
            if path.exists():
                try:
                    return Image.open(path).convert("RGBA").resize((64, 64))
                except Exception:
                    pass

    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    bg_color = (55, 60, 72, 255) if paused else (18, 28, 46, 255)
    accent = (160, 170, 185, 255) if paused else (56, 189, 248, 255)
    spark = (245, 158, 11, 255) if paused else (245, 186, 66, 255)

    draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=bg_color, outline=accent, width=3)
    draw.polygon(
        [(20, 16), (20, 46), (29, 38), (37, 48), (43, 44), (35, 34), (45, 32)],
        fill=accent,
    )
    draw.ellipse((43, 14, 53, 24), fill=spark)
    return img


class AirFlickTrayApp:
    """Windows System Tray host for AirFlick."""

    def __init__(self, camera_index: int | None = None, start_minimized: bool = False) -> None:
        self.icon: pystray.Icon | None = None
        self._settings_lock = threading.Lock()
        self._settings_open = False

        self.tracker = AirFlickTracker(
            camera_index=camera_index,
            tray_mode=True,
            start_minimized=start_minimized,
            on_state_change=self._refresh_tray,
            on_quit_request=self._stop_icon,
        )
        self._tracker_thread = threading.Thread(target=self.tracker.run, daemon=True)

    def _refresh_tray(self) -> None:
        if self.icon is not None:
            self.icon.icon = _load_or_build_icon(paused=self.tracker.paused)
            self.icon.title = (
                "AirFlick — Paused" if self.tracker.paused else "AirFlick — Active"
            )
            self.icon.update_menu()

    def _open_settings(self, _icon: pystray.Icon, _item: MenuItem) -> None:
        with self._settings_lock:
            if self._settings_open:
                return
            self._settings_open = True

        def _run_window() -> None:
            from src.settings_ui import SettingsWindow

            def _mark_closed() -> None:
                with self._settings_lock:
                    self._settings_open = False

            try:
                app = SettingsWindow(self.tracker, on_close=_mark_closed)
                app.mainloop()
            finally:
                _mark_closed()

        threading.Thread(target=_run_window, daemon=True).start()

    def _stop_icon(self) -> None:
        if self.icon is not None:
            self.icon.stop()

    def _on_quit(self, icon: pystray.Icon, _item: MenuItem) -> None:
        self.tracker.stop()
        icon.stop()

    def _build_menu(self) -> Menu:
        return Menu(
            MenuItem(
                "Settings...",
                self._open_settings,
            ),
            MenuItem(
                "Show Camera Preview",
                lambda icon, item: self.tracker.toggle_preview(),
                checked=lambda item: self.tracker.preview_visible,
                default=True,
            ),
            MenuItem(
                "Pause Tracking",
                lambda icon, item: self.tracker.toggle_pause(),
                checked=lambda item: self.tracker.paused,
            ),
            MenuItem(
                "Gesture Cheat Sheet (G)",
                lambda icon, item: self.tracker.open_cheat_sheet(),
            ),
            Menu.SEPARATOR,
            MenuItem(
                "Hand Mode",
                Menu(
                    MenuItem(
                        "Auto Detect",
                        lambda icon, item: self.tracker.set_hand_mode("AUTO"),
                        checked=lambda item: self.tracker.cfg.get("hand_mode") == "AUTO",
                        radio=True,
                    ),
                    MenuItem(
                        "Right Hand",
                        lambda icon, item: self.tracker.set_hand_mode("Right"),
                        checked=lambda item: self.tracker.cfg.get("hand_mode") == "Right",
                        radio=True,
                    ),
                    MenuItem(
                        "Left Hand",
                        lambda icon, item: self.tracker.set_hand_mode("Left"),
                        checked=lambda item: self.tracker.cfg.get("hand_mode") == "Left",
                        radio=True,
                    ),
                ),
            ),
            MenuItem(
                "Features",
                Menu(
                    MenuItem(
                        "Auto-Yield (Physical Mouse)",
                        lambda icon, item: self.tracker.toggle_option("auto_yield_enabled"),
                        checked=lambda item: bool(self.tracker.cfg.get("auto_yield_enabled")),
                    ),
                    MenuItem(
                        "Snap to Lock PC",
                        lambda icon, item: self.tracker.toggle_option("lock_enabled"),
                        checked=lambda item: bool(self.tracker.cfg.get("lock_enabled")),
                    ),
                    MenuItem(
                        "Thumb Wiper (Alt+Tab)",
                        lambda icon, item: self.tracker.toggle_option("thumb_wiper_enabled"),
                        checked=lambda item: bool(self.tracker.cfg.get("thumb_wiper_enabled")),
                    ),
                    MenuItem(
                        "Invert Scroll Direction",
                        lambda icon, item: self.tracker.toggle_option("invert_scroll"),
                        checked=lambda item: bool(self.tracker.cfg.get("invert_scroll")),
                    ),
                    MenuItem(
                        "Show HUD Overlay",
                        lambda icon, item: self.tracker.toggle_option("show_hud"),
                        checked=lambda item: bool(self.tracker.cfg.get("show_hud")),
                    ),
                    MenuItem(
                        "Sound Feedback",
                        lambda icon, item: self.tracker.toggle_option("sound_feedback"),
                        checked=lambda item: bool(self.tracker.cfg.get("sound_feedback", True)),
                    ),
                ),
            ),
            Menu.SEPARATOR,
            MenuItem(
                "Open Config Folder",
                lambda icon, item: open_folder_in_explorer(str(get_app_data_dir())),
            ),
            MenuItem(
                "Reset Settings to Default",
                lambda icon, item: self.tracker.reset_config(),
            ),
            Menu.SEPARATOR,
            MenuItem("Quit AirFlick", self._on_quit),
        )

    def run(self) -> None:
        self._tracker_thread.start()
        self.icon = pystray.Icon(
            name="AirFlick",
            icon=_load_or_build_icon(paused=False),
            title="AirFlick — Active",
            menu=self._build_menu(),
        )
        try:
            self.icon.run()
        finally:
            self.tracker.stop()
            self._tracker_thread.join(timeout=3.0)