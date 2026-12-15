<p align="center">
  <img src="assets/banner.png" alt="AirFlick Banner" width="100%">
</p>

<p align="center">
  <a href="https://github.com/yasinsheykhabdi/AirFlick">
    <img src="https://readme-typing-svg.demolab.com?font=Inter&weight=600&size=20&duration=3200&pause=900&color=38BDF8&center=true&vCenter=true&width=680&lines=Touchless+Windows+Mouse+%26+Gesture+Controller;Zero-Jitter+1-Euro+Filter+%E2%80%A2+Natural+Finger-Bend+Clicks;Snap+to+Lock+PC+%E2%80%A2+Multi-Monitor+%E2%80%A2+100%25+Offline" alt="AirFlick Animated Tagline" />
  </a>
</p>

<p align="center">
  <a href="https://github.com/yasinsheykhabdi/AirFlick/releases/download/v1.0.0/AirFlick-v1.0.0-Setup.exe">
    <img src="https://img.shields.io/badge/⬇_Download_Installer_(Setup.exe)-Recommended-0078D6?style=for-the-badge&logo=windows&logoColor=white" alt="Download AirFlick Installer" height="46">
  </a>
  &nbsp;&nbsp;
  <a href="https://github.com/yasinsheykhabdi/AirFlick/releases/download/v1.0.0/AirFlick-v1.0.0-Portable.exe">
    <img src="https://img.shields.io/badge/⚡_Download_Portable_(.exe)-No_Install-334155?style=for-the-badge&logo=windows&logoColor=white" alt="Download AirFlick Portable" height="46">
  </a>
</p>

<p align="center">
  <sub>Choose <strong>Installer</strong> for Start Menu/Desktop shortcuts & automatic startup, or <strong>Portable</strong> to run directly without installing.<br>
  If Windows SmartScreen appears on first launch, click <strong>More info</strong> → <strong>Run anyway</strong> • <a href="https://github.com/yasinsheykhabdi/AirFlick/releases/latest">All Releases & SHA-256</a></sub>
</p>

<p align="center">
  <sub>Choose <strong>Installer</strong> for Start Menu/Desktop shortcuts & automatic startup, or <strong>Portable</strong> to run directly without installing.<br>
  If Windows SmartScreen appears on first launch, click <strong>More info</strong> → <strong>Run anyway</strong> • <a href="https://github.com/yasinsheykhabdi/AirFlick/releases/latest">All Releases & SHA-256</a></sub>
</p>

<p align="center">
  <a href="https://github.com/yasinsheykhabdi/AirFlick">
    <img src="https://readme-typing-svg.demolab.com?font=Inter&weight=600&size=20&duration=3200&pause=900&color=38BDF8&center=true&vCenter=true&width=680&lines=Touchless+Windows+Mouse+%26+Gesture+Controller;Zero-Jitter+1-Euro+Filter+%E2%80%A2+Natural+Finger-Bend+Clicks;Snap+to+Lock+PC+%E2%80%A2+Multi-Monitor+%E2%80%A2+100%25+Offline" alt="AirFlick Animated Tagline" />
  </a>
</p>

<p align="center">
  <a href="https://github.com/yasinsheykhabdi/AirFlick/releases/download/v1.0.0/AirFlick-v1.0.0-Setup.exe">
    <img src="https://img.shields.io/badge/⬇_Download_for_Windows_(.exe)-v1.0.0-0078D6?style=for-the-badge&logo=windows&logoColor=white" alt="Download AirFlick for Windows" height="44">
  </a>
  &nbsp;
  <a href="https://github.com/yasinsheykhabdi/AirFlick/releases/latest">
    <img src="https://img.shields.io/badge/All_Releases_%26_SHA256-F5BA42?style=for-the-badge&logo=github&logoColor=111827" alt="All Releases" height="44">
  </a>
</p>

<p align="center">
  <sub>⚡ <strong>Portable App — No installation or Python required.</strong> Just double-click to run.<br>
  If Windows SmartScreen appears on first launch, click <strong>More info</strong> → <strong>Run anyway</strong>.</sub>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.0.0-38BDF8?style=flat-square" alt="Version 1.0.0">
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11-0078D6?style=flat-square" alt="Windows 10/11">
  <img src="https://img.shields.io/badge/python-3.10%2B-F5BA42?style=flat-square" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/privacy-100%25%20Offline-22C55E?style=flat-square" alt="100% Offline">
  <img src="https://img.shields.io/badge/license-MIT-8B5CF6?style=flat-square" alt="MIT License">
</p>

---

**AirFlick** turns a standard webcam into a low-latency, natural-feeling Windows pointer and system controller using **MediaPipe Hand Landmarker** and a **1-Euro Filter**. Instead of awkward air-pinches, clicks mimic real mouse button presses by bending your fingers—with automatic left/right-hand adaptation, multi-monitor support, and smart yielding whenever you touch your physical mouse or touchpad.

## ✨ Highlights

- **Zero-Jitter 1-Euro Filtering:** Rock-solid cursor stability on tiny UI buttons with instant response during fast hand movements.
- **Natural Finger-Bend Clicks (Auto-Flipped per Hand):** Automatically detects right or left hand and maps primary/secondary clicks just like a physical mouse.
- **Smart Auto-Yield:** Automatically pauses hand tracking for 2 seconds the moment you move your physical mouse or touchpad.
- **Native Windows System Tray & Dark Settings GUI:** Runs silently in the background with a modern CustomTkinter settings panel, live webcam switcher, and per-monitor targeting.
- **100% Local & Verified:** All computer vision inference runs locally on your CPU with SHA-256 verified model integrity—zero cloud uploads, zero telemetry.

---

## 🖐️ Visual Gesture Guide

### Core Gestures
<p align="center">
  <img src="assets/gestures-core.png" alt="AirFlick Core Gestures" width="100%">
</p>

### Advanced Gestures & Shortcuts
<p align="center">
  <img src="assets/gestures-advanced.png" alt="AirFlick Advanced Gestures" width="100%">
</p>

<details>
<summary><strong>📋 Click to view full text gesture reference table</strong></summary>

<br>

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

</details>

---

## 🚀 Quick Start

### Option A: Standalone Windows App (Recommended)
1. Click the **[Download for Windows (.exe)](https://github.com/yasinsheykhabdi/AirFlick/releases/download/v1.0.0/AirFlick-v1.0.0-Setup.exe)** button at the top of this page.
2. Double-click **`AirFlick-v1.0.0-Setup.exe`** to launch (no installation or Python required).
3. Right-click the **AirFlick** icon in your Windows System Tray (near the clock) to open **Settings...** or toggle the camera preview.

### Option B: Run from Source (Developers)
```bash
git clone [https://github.com/yasinsheykhabdi/AirFlick.git](https://github.com/yasinsheykhabdi/AirFlick.git)
cd AirFlick
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

<details>
<summary><strong>⚙️ CLI Flags & Preview Keyboard Shortcuts</strong></summary>

<br>

**CLI Flags:**
- `python main.py` — Start in Windows System Tray with preview open.
- `python main.py --minimized` — Start silently in the System Tray.
- `python main.py --no-tray` — Run standalone OpenCV preview window only.
- `python main.py --camera 1` — Override saved webcam device index.

**Preview Window Shortcuts:**

| Key | Action | Key | Action |
| :---: | :--- | :---: | :--- |
| **`G`** | Toggle Gesture Cheat Sheet | **`P`** | Pause / Resume Tracking |
| **`+` / `-`** | Adjust Active Frame Margin | **`Y`** | Toggle Auto-Yield (Physical Mouse) |
| **`]` / `[`** | Adjust Scroll Speed | **`L`** | Toggle Snap-to-Lock (`Win + L`) |
| **`M`** | Cycle Hand Mode (`AUTO` / `Right` / `Left`) | **`W`** | Toggle Thumb Wiper (`Alt + Tab`) |
| **`S`** | Invert Scroll Direction | **`R`** | Reset Settings to Default |
| **`H`** | Show / Hide HUD Overlay | **`Esc` / `Q`** | Hide to Tray / Quit App |

</details>

---

## 🔒 Configuration & Security

Settings are saved automatically in your Windows user profile:
```text
%APPDATA%\AirFlick\config.json
```
Official releases include a `SHA256SUMS.txt` file for integrity verification. See [SECURITY.md](SECURITY.md) for full privacy, DLL-hardening, and verification details.

## 📄 License

Released under the [MIT License](LICENSE).

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:0F172A,50:38BDF8,100:F5BA42&height=90&section=footer" width="100%" alt="AirFlick Footer Wave"/>
</p>