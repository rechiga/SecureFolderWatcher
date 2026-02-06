# notifier.py
import requests

class DummyNotifier:
    def notify(self, message: str):
        print(f"[Notify] {message}")

class DiscordWebhookNotifier:
    def __init__(self, webhook_url: str, enabled: bool = True):
        self.webhook_url = webhook_url
        self.enabled = enabled

    def notify(self, message: str):
        if not self.webhook_url:
            return
        if not self.enabled:
            return
        payload = {"content": f"**SecureFolderWatcher**\n{message}"}

        r = requests.post(self.webhook_url, json=payload, timeout=10)
        if r.status_code >= 400:
            raise RuntimeError(f"Discord webhook failed: {r.status_code} {r.text}")
