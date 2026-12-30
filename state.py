import json
from pathlib import Path
from datetime import datetime, timezone

def utc_now():
    return datetime.now(timezone.utc).isoformat()

def load_state(path):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        return {
            "last_update_id": 0,
            "paused": False,
            "watchlist": {},
            "paper_positions": {},
            "signals": {},
            "events": [],
            "last_scan": None,
        }
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        for k, v in {
            "last_update_id": 0, "paused": False, "watchlist": {},
            "paper_positions": {}, "signals": {}, "events": [], "last_scan": None
        }.items():
            data.setdefault(k, v)
        return data
    except Exception:
        # Keep a corrupt file rather than silently overwriting user history.
        raise RuntimeError(f"State file is unreadable: {p}")

def save_state(path, state):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(p)
