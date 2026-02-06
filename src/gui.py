# gui.py
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

from config import load_settings, save_settings
from logger import SecureLogger
from notifier import DiscordWebhookNotifier
from watcher import Watcher

APP_NAME = "SecureFolderWatcher"

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("700x320")
        self.resizable(False, False)

        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = self.project_root / "config" / "settings.json"
        self.settings = load_settings(str(self.settings_path))

        self.watcher = None

        self._build_ui()
        self._load_to_ui()
        self._update_integrity()

        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build_ui(self):
        pad = 10

        frm = ttk.LabelFrame(self, text="設定")
        frm.pack(fill="x", padx=pad, pady=pad)

        # watch_path
        ttk.Label(frm, text="監視フォルダ").grid(row=0, column=0, sticky="w", padx=pad, pady=(pad, 4))
        self.var_watch = tk.StringVar()
        ttk.Entry(frm, textvariable=self.var_watch, width=68).grid(row=0, column=1, sticky="w", padx=pad, pady=(pad, 4))
        ttk.Button(frm, text="参照...", command=self.pick_folder).grid(row=0, column=2, padx=pad, pady=(pad, 4))

        # webhook
        ttk.Label(frm, text="Discord Webhook URL").grid(row=1, column=0, sticky="w", padx=pad, pady=4)
        self.var_webhook = tk.StringVar()
        self.ent_webhook = ttk.Entry(frm, textvariable=self.var_webhook, width=68, show="•")
        self.ent_webhook.grid(row=1, column=1, sticky="w", padx=pad, pady=4)
        ttk.Button(frm, text="表示/非表示", command=self.toggle_mask).grid(row=1, column=2, padx=pad, pady=4)

        # notify enabled
        self.var_enabled = tk.BooleanVar(value=True)
        ttk.Checkbutton(frm, text="通知を有効にする", variable=self.var_enabled).grid(
            row=2, column=1, sticky="w", padx=pad, pady=(4, pad)
        )

        # debounce
        ttk.Label(frm, text="連続イベント抑制（秒）").grid(row=3, column=0, sticky="w", padx=pad, pady=(0, pad))
        self.var_debounce = tk.DoubleVar(value=0.6)
        ttk.Spinbox(frm, from_=0.0, to=5.0, increment=0.1, textvariable=self.var_debounce, width=10).grid(
            row=3, column=1, sticky="w", padx=pad, pady=(0, pad)
        )

        # status
        st = ttk.LabelFrame(self, text="状態")
        st.pack(fill="x", padx=pad, pady=(0, pad))

        self.var_status = tk.StringVar(value="停止中")
        ttk.Label(st, text="監視状態：").grid(row=0, column=0, sticky="w", padx=pad, pady=pad)
        ttk.Label(st, textvariable=self.var_status).grid(row=0, column=1, sticky="w", padx=0, pady=pad)

        self.var_integrity = tk.StringVar(value="-")
        ttk.Label(st, text="ログ整合性：").grid(row=1, column=0, sticky="w", padx=pad, pady=(0, pad))
        ttk.Label(st, textvariable=self.var_integrity).grid(row=1, column=1, sticky="w", padx=0, pady=(0, pad))

        btns = ttk.Frame(st)
        btns.grid(row=0, column=2, rowspan=2, sticky="e", padx=pad, pady=pad)

        self.btn_save = ttk.Button(btns, text="保存", command=self.save_from_ui)
        self.btn_save.grid(row=0, column=0, padx=(0, 8))

        self.btn_check = ttk.Button(btns, text="整合性チェック", command=self._update_integrity)
        self.btn_check.grid(row=0, column=1, padx=(0, 8))

        self.btn_start = ttk.Button(btns, text="監視開始", command=self.start_watch)
        self.btn_start.grid(row=0, column=2, padx=(0, 8))

        self.btn_stop = ttk.Button(btns, text="停止", command=self.stop_watch, state="disabled")
        self.btn_stop.grid(row=0, column=3)

        st.columnconfigure(1, weight=1)

        note = ttk.Label(
            self,
            text="※ 設定変更は保存後に「停止 → 監視開始」を行うと反映されます。",
        )
        note.pack(anchor="w", padx=10, pady=(0, 10))


    def toggle_mask(self):
        self.ent_webhook.config(show="" if self.ent_webhook.cget("show") else "•")

    def pick_folder(self):
        p = filedialog.askdirectory(title="監視するフォルダを選択")
        if p:
            self.var_watch.set(p)

    def _load_to_ui(self):
        self.var_watch.set(self.settings.get("watch_path", ""))
        self.var_webhook.set(self.settings.get("discord_webhook_url", ""))
        self.var_enabled.set(bool(self.settings.get("notify_enabled", True)))
        self.var_debounce.set(float(self.settings.get("debounce_seconds", 0.6)))

    def save_from_ui(self):
        s = dict(self.settings)
        s["watch_path"] = self.var_watch.get().strip()
        s["discord_webhook_url"] = self.var_webhook.get().strip()
        s["notify_enabled"] = bool(self.var_enabled.get())
        try:
            s["debounce_seconds"] = float(self.var_debounce.get())
        except Exception:
            messagebox.showerror("エラー", "連続イベント抑制（秒）は数値で入力してください。")
            return

        save_settings(str(self.settings_path), s)
        self.settings = s
        messagebox.showinfo("保存", "設定を保存しました。")

    def _update_integrity(self):
        logger = SecureLogger(str(self.project_root / "logs" / "access.jsonl"))
        ok, msg = logger.verify()

        if ok:
            self.var_integrity.set("OK（ログ改ざんは検出されませんでした）")
        else:
            self.var_integrity.set("NG（ログが改ざんされた可能性があります）")


    def start_watch(self):
        watch_path = self.var_watch.get().strip()
        if not watch_path:
            messagebox.showerror("エラー", "監視フォルダが未設定です。")
            return

        Path(watch_path).mkdir(parents=True, exist_ok=True)

        notifier = DiscordWebhookNotifier(
            webhook_url=self.var_webhook.get().strip(),
            enabled=bool(self.var_enabled.get())
        )
        logger = SecureLogger(str(self.project_root / "logs" / "access.jsonl"))

        self._update_integrity()

        self.watcher = Watcher(
            watch_path,
            logger,
            notifier,
            recursive=True,
            debounce_seconds=float(self.var_debounce.get())
        )
        self.watcher.start_async()

        self.var_status.set("監視中")
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")

    def stop_watch(self):
        if self.watcher and self.watcher.is_running:
            self.watcher.stop()
        self.var_status.set("停止中")
        self.btn_start.config(state="normal")
        self.btn_stop.config(state="disabled")

    def on_close(self):
        try:
            self.stop_watch()
        except Exception:
            pass
        self.destroy()
