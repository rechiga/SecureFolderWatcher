# main.py
print("=== main.py started ===")

import os
from pathlib import Path

from watcher import Watcher
from logger import SecureLogger
from notifier import DiscordWebhookNotifier
from config import load_settings

def main():
    # settings.json の場所（プロジェクト直下の config を指す）
    project_root = Path(__file__).resolve().parent.parent
    settings_path = project_root / "config" / "settings.json"
    settings = load_settings(str(settings_path))

    watch_path = settings["watch_path"]
    if not watch_path:
        raise RuntimeError("settings.json の watch_path が空です。監視対象フォルダを設定してください。")

    os.makedirs(watch_path, exist_ok=True)

    logger = SecureLogger(str(project_root / "logs" / "access.log"))

    notifier = DiscordWebhookNotifier(
        webhook_url=settings["discord_webhook_url"],
        enabled=bool(settings.get("notify_enabled", True))
    )

    ok, msg = logger.verify()
    print(f"[Log Verify] {msg}")
    if not ok:
        print("[Log Verify] WARNING: log may be tampered!")

    watcher = Watcher(
        watch_path,
        logger,
        notifier,
        recursive=True,
        debounce_seconds=float(settings.get("debounce_seconds", 0.6))
    )
    watcher.start()

if __name__ == "__main__":
    main()
