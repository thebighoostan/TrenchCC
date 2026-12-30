import httpx
import logging

log = logging.getLogger(__name__)

class Telegram:
    def __init__(self, token, chat_id):
        self.token = token
        self.chat_id = chat_id
        self.base = f"https://api.telegram.org/bot{token}"

    @property
    def ready(self):
        return bool(self.token and self.chat_id)

    def send(self, text):
        if not self.ready:
            log.warning("Telegram credentials missing; alert not sent.")
            return False
        try:
            r = httpx.post(f"{self.base}/sendMessage", json={
                "chat_id": self.chat_id, "text": text,
                "disable_web_page_preview": True
            }, timeout=15)
            r.raise_for_status()
            return True
        except Exception as e:
            log.warning("Telegram send failed: %s", e)
            return False

    def updates(self, offset):
        if not self.ready:
            return []
        try:
            r = httpx.get(f"{self.base}/getUpdates", params={
                "offset": offset, "timeout": 1, "allowed_updates": ["message"]
            }, timeout=8)
            r.raise_for_status()
            return r.json().get("result", [])
        except Exception as e:
            log.warning("Telegram getUpdates failed: %s", e)
            return []
