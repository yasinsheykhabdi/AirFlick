<p align="center">
  <img src="assets/banner.png" alt="AirFlick Banner" width="100%">
</p>

<h1 align="center">AirFlick</h1>
<p align="center">
  <strong>Touchless Windows mouse & gesture controller powered by your webcam.</strong>
</p>

<p align="center">
  <img src="[https://img.shields.io/badge/version-1.0.0-38BDF8?style=flat-square](https://img.shields.io/badge/version-1.0.0-38BDF8?style=flat-square)" alt="Version 1.0.0">
  <img src="[https://img.shields.io/badge/platform-Windows%2010%2F11-0078D6?style=flat-square](https://img.shields.io/badge/platform-Windows%2010%2F11-0078D6?style=flat-square)" alt="Windows 10/11">
  <img src="[https://img.shields.io/badge/python-3.10%2B-F5BA42?style=flat-square](https://img.shields.io/badge/python-3.10%2B-F5BA42?style=flat-square)" alt="Python 3.10+">
  <img src="[https://img.shields.io/badge/license-MIT-22C55E?style=flat-square](https://img.shields.io/badge/license-MIT-22C55E?style=flat-square)" alt="MIT License">
</p>

---

**AirFlick** turns a standard webcam into a low-latency, natural-feeling Windows pointer and system controller using **MediaPipe Hand Landmarker** and a **1-Euro Filter**. Instead of awkward air-pinches, clicks mimic real mouse button presses by bending your fingers—with automatic left/right-hand adaptation, multi-monitor support, and smart yielding whenever you touch your physical mouse or touchpad.

## Highlights

- **Zero-Jitter 1-Euro Filtering:** Rock-solid cursor stability on tiny UI buttons with instant response during fast hand movements.
- **Natural Finger-Bend Clicks (Auto-Flipped per Hand):** Automatically detects right or left hand and maps primary/secondary clicks just like a physical mouse.
- **Smart Auto-Yield:** Automatically pauses hand tracking for 2 seconds the moment you move your physical mouse or touchpad.
- **Native Windows System Tray & Dark Settings GUI:** Runs silently in the background with a modern CustomTkinter settings panel, live webcam switcher, and per-monitor targeting.
- **100% Local & Private:** All computer vision inference runs locally on your CPU with SHA-256 verified model integrity—zero cloud uploads, zero telemetry.

## Gesture Reference

| Hand Gesture | Windows Action | Notes |
| :--- | :--- | :--- |
| **Open Palm** | Move Cursor | Mapped within the active golden frame |
| **Bend Index / Middle Finger** | Left Click & Drag | Hold bent for `0.3s` to drag & drop |
| **Bend Middle / Index Finger** | Right Click | Automatically adapts to Right or Left hand |
| **Bend Ring Finger** | Middle Click | Open links in new tab / close tabs |
| **Index + Middle Up** | 2D Joystick Scroll | Move up/down or left/right smoothly |
| **Thumb + Index Pinch** | Browser Back (`XButton1`) | Quick back navigation |
| **Ring + Pinky Pinch** | Browser Forward (`XButton2`) | Quick forward navigation |
| **Thumb Only** | Volume Up/Down & `Alt+Tab` | Tilt left/right (Thumb Wiper) to switch windows |
| **Pinky Only** | Switch Browser Tabs | Tilt left/right for `Ctrl+Tab` / `Ctrl+Shift+Tab` |
| **Index + Pinky Up** | Zoom In / Out | Sends `Ctrl + Scroll` |
| **Shaka (`Thumb + Pinky`)** | Play / Pause Media | Global Windows media toggle |
| **3 Fingers Up (Thumb Tucked)** | Show Desktop (`Win + D`) | Hold briefly to trigger |
| **4 Fingers Up (Thumb Tucked)** | Task View (`Win + Tab`) | View all open windows & desktops |
| **Finger Snap (`Thumb + Middle`)** | Lock PC (`Win + L`) | Instant workstation lock (can be toggled off) |
| **Closed Fist** | Clutch / Pause Cursor | Reposition your hand without moving cursor |

## Quick Start

### Option A: Download Standalone App (Recommended)
1. Go to the [**Releases**](https://github.com/yasinsheykhabdi/AirFlick/releases) page.
2. Download **`AirFlick-v1.0.0-win64.exe`** and run it (no Python installation required).
3. Right-click the **AirFlick** icon in your Windows System Tray (near the clock) to open **Settings...** or toggle the camera preview.

### Option B: Run from Source
```bash
git clone https://github.com/yasinsheykhabdi/AirFlick.git
cd AirFlick
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

### CLI Flags
- `python main.py` — Start in Windows System Tray with preview open.
- `python main.py --minimized` — Start silently in the System Tray.
- `python main.py --no-tray` — Run standalone OpenCV preview window only.
- `python main.py --camera 1` — Override saved webcam device index.

## Preview Keyboard Shortcuts

| Key | Action | Key | Action |
| :---: | :--- | :---: | :--- |
| **`G`** | Toggle Gesture Cheat Sheet | **`P`** | Pause / Resume Tracking |
| **`+` / `-`** | Adjust Active Frame Margin | **`Y`** | Toggle Auto-Yield (Physical Mouse) |
| **`]` / `[`** | Adjust Scroll Speed | **`L`** | Toggle Snap-to-Lock (`Win + L`) |
| **`M`** | Cycle Hand Mode (`AUTO` / `Right` / `Left`) | **`W`** | Toggle Thumb Wiper (`Alt + Tab`) |
| **`S`** | Invert Scroll Direction | **`R`** | Reset Settings to Default |
| **`H`** | Show / Hide HUD Overlay | **`Esc` / `Q`** | Hide to Tray / Quit App |

## Configuration & Security

Settings are saved automatically in your Windows user profile:
```text
%APPDATA%\AirFlick\config.json
```
Official releases include a `SHA256SUMS.txt` file for integrity verification. See [SECURITY.md](SECURITY.md) for full privacy and verification details.

## License

Released under the [MIT License](LICENSE).