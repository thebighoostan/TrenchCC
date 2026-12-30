from datetime import datetime, timezone
from dateutil import parser as dateparser

GECKO = "https://api.geckoterminal.com/api/v2"
DEX = "https://api.dexscreener.com"

def _age_hours(created):
    if not created:
        return None
    try:
        dt = dateparser.isoparse(created)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0.0, (datetime.now(timezone.utc) - dt).total_seconds() / 3600)
    except Exception:
        return None

def discover_new_pools(api, cfg):
    found = []
    for chain, settings in cfg["chains"].items():
        if not settings.get("enabled"):
            continue
        network = settings["gecko_network"]
        url = f"{GECKO}/networks/{network}/new_pools"
        payload = api.get_json(url, params={"page": 1})
        rows = (payload or {}).get("data", [])
        for row in rows[:cfg["discovery"]["max_candidates_per_chain"]]:
            a = row.get("attributes", {})
            rel = row.get("relationships", {})
            base_rel = (rel.get("base_token", {}).get("data") or {})
            token_id = base_rel.get("id", "")
            token_address = token_id.split("_", 1)[-1] if "_" in token_id else ""
            pool_address = a.get("address")
            found.append({
                "chain": chain,
                "network": network,
                "dex_chain": settings["dexscreener_chain"],
                "pool_address": pool_address,
                "token_address": token_address,
                "pool_name": a.get("name", "Unknown pool"),
                "created_at": a.get("pool_created_at"),
                "age_hours": _age_hours(a.get("pool_created_at")),
                "gecko_reserve_usd": _float(a.get("reserve_in_usd")),
                "gecko_volume_24h": _float((a.get("volume_usd") or {}).get("h24")),
            })
    return found

def _float(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None

def enrich_with_dexscreener(api, candidate):
    token = candidate.get("token_address")
    if not token:
        return candidate
    url = f"{DEX}/latest/dex/tokens/{token}"
    data = api.get_json(url)
    pairs = (data or {}).get("pairs") or []
    pairs = [p for p in pairs if p.get("chainId") == candidate["dex_chain"]]
    if not pairs:
        return candidate
    # Prefer the deepest pool on the intended chain.
    pairs.sort(key=lambda p: _float((p.get("liquidity") or {}).get("usd")) or 0, reverse=True)
    p = pairs[0]
    tx = p.get("txns") or {}
    m5 = tx.get("m5") or {}
    h1 = tx.get("h1") or {}
    h24 = tx.get("h24") or {}
    candidate.update({
        "pair_address": p.get("pairAddress"),
        "dex_url": p.get("url"),
        "symbol": ((p.get("baseToken") or {}).get("symbol") or "UNKNOWN")[:20],
        "name": ((p.get("baseToken") or {}).get("name") or candidate["pool_name"])[:60],
        "price_usd": _float(p.get("priceUsd")),
        "market_cap_usd": _float(p.get("marketCap")),
        "fdv_usd": _float(p.get("fdv")),
        "liquidity_usd": _float((p.get("liquidity") or {}).get("usd")),
        "volume_5m_usd": _float((p.get("volume") or {}).get("m5")),
        "volume_1h_usd": _float((p.get("volume") or {}).get("h1")),
        "volume_24h_usd": _float((p.get("volume") or {}).get("h24")),
        "buys_5m": int(m5.get("buys") or 0),
        "sells_5m": int(m5.get("sells") or 0),
        "buys_1h": int(h1.get("buys") or 0),
        "sells_1h": int(h1.get("sells") or 0),
        "buys_24h": int(h24.get("buys") or 0),
        "sells_24h": int(h24.get("sells") or 0),
        "price_change_5m_pct": _float((p.get("priceChange") or {}).get("m5")),
        "price_change_1h_pct": _float((p.get("priceChange") or {}).get("h1")),
        "price_change_24h_pct": _float((p.get("priceChange") or {}).get("h24")),
    })
    return candidate
