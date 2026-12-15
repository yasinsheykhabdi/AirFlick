import hashlib
import json
import os
import ssl
import sys
import urllib.request
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)

MAX_CONFIG_BYTES = 65_536
MAX_MODEL_BYTES = 25 * 1024 * 1024  # 25 MB safety ceiling

DEFAULT_CONFIG: dict[str, Any] = {
    "margin_x": 0.16,
    "margin_y": 0.16,
    "invert_scroll": False,
    "scroll_speed_mult": 1.0,
    "lock_enabled": True,
    "thumb_wiper_enabled": True,
    "auto_yield_enabled": True,
    "show_hud": True,
    "hand_mode": "AUTO",
    "one_euro_min_cutoff": 1.2,
    "one_euro_beta": 12.0,
    "one_euro_d_cutoff": 1.0,
    "sound_feedback": True,
    "camera_index": 0,
    "monitor_mode": "PRIMARY",
}

NUMERIC_BOUNDS: dict[str, tuple[float, float]] = {
    "margin_x": (0.05, 0.35),
    "margin_y": (0.05, 0.35),
    "scroll_speed_mult": (0.4, 3.0),
    "one_euro_min_cutoff": (0.1, 10.0),
    "one_euro_beta": (0.0, 100.0),
    "one_euro_d_cutoff": (0.1, 10.0),
    "camera_index": (0, 16),
}

ALLOWED_HAND_MODES = {"AUTO", "Right", "Left"}


def get_app_data_dir() -> Path:
    """Return the per-user AppData directory for AirFlick configuration and model files."""
    base = os.environ.get("APPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Roaming"
    app_dir = root / "AirFlick"
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


def get_config_path() -> Path:
    return get_app_data_dir() / "config.json"


def get_model_path() -> Path:
    return get_app_data_dir() / "hand_landmarker.task"


def compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65_536), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def _get_expected_model_sha256() -> str | None:
    manifest = PROJECT_ROOT / "assets" / "hand_landmarker.task.sha256"
    if manifest.exists():
        text = manifest.read_text(encoding="utf-8").strip().split()[0].lower()
        if len(text) == 64:
            return text
    return None


def _is_valid_model(path: Path, expected_sha256: str | None) -> bool:
    if not path.is_file():
        return False
    size = path.stat().st_size
    if size <= 1024 or size > MAX_MODEL_BYTES:
        return False
    if expected_sha256 is not None:
        return compute_sha256(path) == expected_sha256
    return True


def _download_model_secure(dest: Path, expected_sha256: str | None) -> None:
    if not MODEL_URL.startswith("https://"):
        raise ValueError("Insecure model download URL rejected.")

    tmp_path = dest.with_suffix(".task.tmp")
    ctx = ssl.create_default_context()
    digest = hashlib.sha256()
    total_bytes = 0

    try:
        with urllib.request.urlopen(MODEL_URL, context=ctx, timeout=30) as resp:
            with tmp_path.open("wb") as out:
                while True:
                    chunk = resp.read(65_536)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > MAX_MODEL_BYTES:
                        raise RuntimeError("Downloaded model exceeded maximum allowed size.")
                    digest.update(chunk)
                    out.write(chunk)

        if expected_sha256 is not None and digest.hexdigest().lower() != expected_sha256:
            raise RuntimeError("Downloaded model failed SHA-256 integrity verification.")

        os.replace(tmp_path, dest)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def ensure_model() -> str:
    """Ensure the MediaPipe model exists locally and passes SHA-256 integrity checks."""
    model_path = get_model_path()
    expected_sha256 = _get_expected_model_sha256()

    if _is_valid_model(model_path, expected_sha256):
        return str(model_path)

    if model_path.exists():
        model_path.unlink(missing_ok=True)

    bundled = PROJECT_ROOT / "assets" / "hand_landmarker.task"
    if _is_valid_model(bundled, expected_sha256):
        tmp_path = model_path.with_suffix(".task.tmp")
        tmp_path.write_bytes(bundled.read_bytes())
        os.replace(tmp_path, model_path)
        return str(model_path)

    print("Downloading verified hand_landmarker.task model...")
    _download_model_secure(model_path, expected_sha256)
    return str(model_path)


def _sanitize_config(raw: dict[str, Any]) -> dict[str, Any]:
    cfg = DEFAULT_CONFIG.copy()
    for key, default_val in DEFAULT_CONFIG.items():
        if key not in raw:
            continue
        val = raw[key]

        if isinstance(default_val, bool):
            if isinstance(val, bool):
                cfg[key] = val
        elif key in NUMERIC_BOUNDS and isinstance(val, (int, float)) and not isinstance(val, bool):
            lo, hi = NUMERIC_BOUNDS[key]
            clamped = max(lo, min(hi, float(val)))
            cfg[key] = int(round(clamped)) if isinstance(default_val, int) else clamped
        elif key == "hand_mode" and isinstance(val, str) and val in ALLOWED_HAND_MODES:
            cfg[key] = val
        elif key == "monitor_mode" and isinstance(val, str):
            upper = val.strip().upper()
            if upper in ("PRIMARY", "ALL") or (upper.isdigit() and 0 <= int(upper) <= 15):
                cfg[key] = upper
    return cfg


def load_config() -> dict[str, Any]:
    """Load and sanitize user config from AppData."""
    path = get_config_path()
    if path.is_file():
        try:
            if path.stat().st_size <= MAX_CONFIG_BYTES:
                raw = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    return _sanitize_config(raw)
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()


def save_config(cfg: dict[str, Any]) -> None:
    """Atomically persist sanitized user config to AppData."""
    sanitized = _sanitize_config(cfg)
    path = get_config_path()
    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(sanitized, indent=2), encoding="utf-8")
    os.replace(tmp_path, path)