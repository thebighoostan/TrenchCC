from pathlib import Path
import os
import yaml

ROOT = Path(__file__).resolve().parents[1]

def load_config():
    with (ROOT / "config.yaml").open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["_root"] = str(ROOT)
    cfg["_telegram_token"] = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    cfg["_telegram_chat_id"] = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    cfg["_goplus_app_key"] = os.getenv("GOPLUS_APP_KEY", "").strip()
    cfg["_goplus_app_secret"] = os.getenv("GOPLUS_APP_SECRET", "").strip()
    return cfg
