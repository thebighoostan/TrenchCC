def score_candidate(c, security, cfg):
    d = cfg["discovery"]
    weights = cfg["scoring"]["weights"]
    score = 0
    reasons = []
    flags = security.get("flags", [])

    mc = c.get("market_cap_usd")
    if mc is None:
        mc = c.get("fdv_usd")
        mc_proxy = True
    else:
        mc_proxy = False

    if mc is not None and d["market_cap_min_usd"] <= mc <= d["market_cap_max_usd"]:
        score += weights["market_cap_fit"]
        reasons.append("Market-cap target band")
    else:
        reasons.append("Outside target market-cap band")

    liq = c.get("liquidity_usd") or c.get("gecko_reserve_usd") or 0
    liq_score = min(1, liq / max(d["min_liquidity_usd"] * 2, 1))
    score += weights["liquidity"] * liq_score
    if liq >= d["min_liquidity_usd"]:
        reasons.append("Liquidity above configured floor")
    else:
        flags.append("Liquidity below configured floor")

    vol = c.get("volume_24h_usd") or c.get("gecko_volume_24h") or 0
    vol_score = min(1, vol / 10000)
    score += weights["volume"] * vol_score
    if vol < d["min_24h_volume_usd"]:
        flags.append("Very low 24h volume")

    buys = c.get("buys_5m", 0)
    sells = c.get("sells_5m", 0)
    total = buys + sells
    buyer_ratio = buys / total if total else 0
    score += weights["buyer_activity"] * min(1, buyer_ratio / 0.7) * min(1, total / 10)
    if total >= 8 and buyer_ratio >= 0.62:
        reasons.append("Recent buy-side activity")

    change = c.get("price_change_5m_pct")
    if change is not None:
        # Reward modest positive momentum; penalize extreme short-term spikes.
        momentum = max(0, min(1, (change + 2) / 12))
        if change > 35:
            momentum *= 0.25
            flags.append("Extreme 5m price spike; chase risk")
        score += weights["momentum"] * momentum
    else:
        score += weights["momentum"] * 0.25

    age = c.get("age_hours")
    if age is not None:
        age_max = max(d["max_pool_age_hours"], 1)
        score += weights["pool_age"] * max(0, 1 - age / age_max)
        if age > d["max_pool_age_hours"]:
            flags.append("Pool older than discovery window")

    if security.get("status") == "checked":
        score += weights["contract_safety"] * (0.75 if not security.get("flags") else 0.2)
        score += weights["holder_safety"] * 0.45  # conservative: holder data often incomplete
    else:
        flags.append("Security check unavailable; not verified")

    score = round(max(0, min(100, score)))
    if mc_proxy:
        flags.append("FDV used as market-cap proxy; circulating market cap unavailable")

    # Hard vetoes: unknown security is not automatically a pass.
    hard = []
    if security.get("status") != "checked":
        hard.append("Security provider did not return a usable report")
    hard.extend(security.get("flags", []))
    if liq < d["min_liquidity_usd"]:
        hard.append("Liquidity floor not met")
    if mc is None or not (d["market_cap_min_usd"] <= mc <= d["market_cap_max_usd"]):
        hard.append("Market-cap band not verified")

    c["market_cap_basis"] = "fdv_proxy" if mc_proxy else "reported_market_cap"
    c["scoring_market_cap_usd"] = mc
    c["score"] = score
    c["reasons"] = reasons
    c["flags"] = list(dict.fromkeys(flags))
    c["hard_vetoes"] = list(dict.fromkeys(hard))
    c["security"] = security
    return c
