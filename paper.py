from datetime import datetime, timezone

def now():
    return datetime.now(timezone.utc).isoformat()

def mark_positions(state, cfg):
    closed = []
    max_age = cfg["paper_trading"]["max_position_age_hours"]
    for key, pos in list(state["paper_positions"].items()):
        price = pos.get("current_price") or pos.get("entry_price")
        if not price:
            continue
        entry = pos["entry_price"]
        pnl_pct = ((price - entry) / entry) * 100 if entry else 0
        pos["pnl_pct"] = round(pnl_pct, 2)
        age_hours = 0
        try:
            opened = datetime.fromisoformat(pos["opened_at"])
            age_hours = (datetime.now(timezone.utc) - opened).total_seconds() / 3600
        except Exception:
            pass
        reason = None
        if pnl_pct <= -cfg["paper_trading"]["stop_loss_pct"]:
            reason = "Paper stop-loss threshold"
        elif pnl_pct >= cfg["paper_trading"]["take_profit_pct"]:
            reason = "Paper take-profit threshold"
        elif age_hours >= max_age:
            reason = "Maximum paper position age"
        if reason:
            pos["closed_at"] = now()
            pos["close_price"] = price
            pos["close_reason"] = reason
            pos["realized_pnl_usd"] = round(pos["size_usd"] * pnl_pct / 100, 2)
            state.setdefault("events", []).append({
                "type": "paper_close", "symbol": pos["symbol"],
                "reason": reason, "pnl_pct": round(pnl_pct, 2), "at": now()
            })
            closed.append(pos.copy())
            del state["paper_positions"][key]
    return closed

def open_paper_position(state, candidate, cfg):
    if not cfg["paper_trading"]["enabled"]:
        return None
    if len(state["paper_positions"]) >= cfg["paper_trading"]["max_open_positions"]:
        return None
    key = f"{candidate['chain']}:{candidate.get('token_address')}"
    if key in state["paper_positions"]:
        return None
    price = candidate.get("price_usd")
    if not price or price <= 0:
        return None
    pos = {
        "chain": candidate["chain"], "token_address": candidate.get("token_address"),
        "symbol": candidate.get("symbol", "UNKNOWN"), "name": candidate.get("name", ""),
        "entry_price": price, "current_price": price,
        "size_usd": cfg["paper_trading"]["paper_entry_usd"],
        "opened_at": now(), "score": candidate["score"],
        "dex_url": candidate.get("dex_url"),
    }
    state["paper_positions"][key] = pos
    return pos
