# watcher.py
import time
import threading
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


class WatchHandler(FileSystemEventHandler):
    def __init__(self, watch_root: str, logger, notifier, debounce_seconds: float = 0.6):
        self.watch_root = Path(watch_root).resolve()
        self.logger = logger
        self.notifier = notifier
        self.debounce_seconds = debounce_seconds
        self._last_seen: dict[tuple[str, str], float] = {}

    def _display_path(self, raw_path: str) -> str:
        """表示用に必ず watch_root\相対パス へ寄せる（安定表示）"""
        try:
            p = Path(raw_path).resolve()
            rel = p.relative_to(self.watch_root)
            return str(self.watch_root / rel)
        except Exception:
            # relative_to が失敗したら、最低限の正規化だけ
            try:
                return str(Path(raw_path))
            except Exception:
                return raw_path

    def _should_emit(self, event_type: str, display_path: str) -> bool:
        now = time.time()
        key = (event_type, display_path)
        last = self._last_seen.get(key, 0.0)
        if now - last < self.debounce_seconds:
            return False
        self._last_seen[key] = now
        return True

    def _emit(self, event_type: str, raw_path: str, prefix: str):
        dp = self._display_path(raw_path)
        if not self._should_emit(event_type, dp):
            return
        jp_message = {
            "File created": "ファイルが新規作成されました",
            "File modified": "ファイルが変更（保存）されました",
            "File deleted": "ファイルが削除されました",
        }.get(event_type, event_type)

        message = f"{prefix} {jp_message}: `{dp}`"
        self.logger.write_log(message, meta={"event_type": event_type, "path": dp})
        self.notifier.notify(message)

    def on_created(self, event):
        if event.is_directory:
            return
        self._emit("File created", event.src_path, "✅")

    def on_modified(self, event):
        if event.is_directory:
            return
        self._emit("File modified", event.src_path, "⚠️")

    def on_deleted(self, event):
        if event.is_directory:
            return
        self._emit("File deleted", event.src_path, "🚨")

    def on_moved(self, event):
        if event.is_directory:
            return
        src = self._display_path(event.src_path)
        dst = self._display_path(getattr(event, "dest_path", ""))

        key_path = f"{src} -> {dst}"
        if not self._should_emit("File moved", key_path):
            return

        message = (
            "🔁 ファイル名が変更されました / 移動されました\n"
            f"変更前：`{src}`\n"
            f"変更後：`{dst}`"
        )

        self.logger.write_log(message, meta={"event_type": "File moved", "src": src, "dst": dst})
        self.notifier.notify(message)

class Watcher:
    def __init__(self, path: str, logger, notifier, recursive: bool = True, debounce_seconds: float = 0.6):
        self.path = str(Path(path).resolve())
        self.recursive = recursive
        self.logger = logger
        self.notifier = notifier
        self.debounce_seconds = debounce_seconds

        self._observer = None
        self._thread = None
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    def start_async(self):
        """GUI向け：別スレッドで監視開始"""
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        try:
            handler = WatchHandler(self.path, self.logger, self.notifier, debounce_seconds=self.debounce_seconds)
            self._observer = Observer()
            self._observer.schedule(handler, self.path, recursive=self.recursive)
            self._observer.start()

            while self._running:
                time.sleep(0.2)

        finally:
            if self._observer:
                self._observer.stop()
                self._observer.join()
            self._observer = None
            self._running = False

    def stop(self):
        """GUI向け：監視停止"""
        self._running = False
