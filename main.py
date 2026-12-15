import argparse
import ctypes
import sys

from src.os_actions import SingleInstanceLock, show_info_dialog


def _harden_windows_process() -> None:
    """Remove the current working directory from the Windows DLL search path."""
    if sys.platform == "win32" and hasattr(ctypes, "windll"):
        try:
            ctypes.windll.kernel32.SetDllDirectoryW("")
        except Exception:
            pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="AirFlick — Touchless Windows Mouse")
    parser.add_argument(
        "--no-tray",
        action="store_true",
        help="Run directly with the camera preview window without System Tray.",
    )
    parser.add_argument(
        "--minimized",
        action="store_true",
        help="Start silently in the System Tray with the camera preview hidden.",
    )
    parser.add_argument(
        "--camera",
        type=int,
        default=None,
        help="Override saved webcam device index (e.g. 0, 1).",
    )
    return parser.parse_args()


def main() -> None:
    _harden_windows_process()
    args = parse_args()
    lock = SingleInstanceLock()
    if not lock.acquire():
        show_info_dialog(
            "AirFlick",
            "AirFlick is already running in the system tray.",
        )
        sys.exit(0)

    try:
        if args.no_tray:
            from src.tracker import AirFlickTracker

            AirFlickTracker(camera_index=args.camera, tray_mode=False).run()
        else:
            from src.tray_app import AirFlickTrayApp

            AirFlickTrayApp(
                camera_index=args.camera,
                start_minimized=args.minimized,
            ).run()
    finally:
        lock.release()


if __name__ == "__main__":
    main()