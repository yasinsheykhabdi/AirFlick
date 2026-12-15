import json
import os
import urllib.request
from pathlib import Path
from typing import Any

APP_NAME = "AirFlick"
MODEL_FILENAME = "hand_landmarker.task"
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_CONFIG: dict[str, Any] = {
    "margin_x": 0.16,
    "margin_y": 0.16,
    "scroll_speed_mult": 1.0,
    "invert_scroll": False,
    "lock_enabled": True,
    "thumb_wiper_enabled": True,
    "auto_yield_enabled": True,
    "hand_mode": "AUTO",
    "show_hud": True,
    "one_euro_min_cutoff": 1.2,
    "one_euro_beta": 12.0,
    "one_euro_d_cutoff": 1.0,
    "sound_feedback": True,
    "camera_index": 0,
    "monitor_mode": "PRIMARY",
}


def get_app_data_dir() -> Path:
    """Return the per-user writable data directory (%APPDATA%\\AirFlick on Windows)."""
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) / APP_NAME if appdata else Path.home() / f".{APP_NAME.lower()}"
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_config_path() -> Path:
    return get_app_data_dir() / "config.json"


def load_config(config_path: Path | None = None) -> dict[str, Any]:
    path = config_path or get_config_path()
    cfg = DEFAULT_CONFIG.copy()
    if path.exists():
        try:
            with path.open(encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for key, val in data.items():
                    if key in cfg:
                        cfg[key] = val
        except Exception as exc:
            print(f"Error reading config.json (falling back to defaults): {exc}")
    return cfg


def save_config(cfg: dict[str, Any], config_path: Path | None = None) -> None:
    path = config_path or get_config_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception as exc:
        print(f"Error saving config.json: {exc}")


def ensure_model() -> str:
    """Locate hand_landmarker.task locally or download it into AppData."""
    candidates = [
        PROJECT_ROOT / MODEL_FILENAME,
        PROJECT_ROOT / "assets" / MODEL_FILENAME,
        get_app_data_dir() / MODEL_FILENAME,
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)

    target = get_app_data_dir() / MODEL_FILENAME
    print(f"Downloading {MODEL_FILENAME} to {target} ...")
    urllib.request.urlretrieve(MODEL_URL, target)
    print("Model download complete.")
    return str(target)