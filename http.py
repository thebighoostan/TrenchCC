import httpx
import logging

log = logging.getLogger(__name__)

class API:
    def __init__(self, timeout=15):
        self.client = httpx.Client(
            timeout=timeout,
            headers={"User-Agent": "TrenchCC/1.0 research-scanner"}
        )

    def get_json(self, url, params=None, headers=None):
        try:
            r = self.client.get(url, params=params, headers=headers)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            log.warning("GET failed %s: %s", url, e)
            return None

    def post_json(self, url, payload=None):
        try:
            r = self.client.post(url, json=payload or {})
            r.raise_for_status()
            return r.json()
        except Exception as e:
            log.warning("POST failed %s: %s", url, e)
            return None

    def close(self):
        self.client.close()
