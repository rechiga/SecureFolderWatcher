# config.py
import json
from pathlib import Path

DEFAULT_SETTINGS = {
    "watch_path": "",
    "discord_webhook_url": "",
    "notify_enabled": True,
    "debounce_seconds": 0.6
}

def load_settings(settings_path: str) -> dict:
    p = Path(settings_path)
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        save_settings(settings_path, DEFAULT_SETTINGS)
        return dict(DEFAULT_SETTINGS)

    with p.open("r", encoding="utf-8") as f:
        data = json.load(f)

    # 足りないキーがあっても落ちないようにマージ
    merged = dict(DEFAULT_SETTINGS)
    merged.update(data or {})
    return merged

def save_settings(settings_path: str, settings: dict) -> None:
    p = Path(settings_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)
