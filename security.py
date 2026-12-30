from urllib.parse import quote

GOPLUS = "https://api.gopluslabs.io/api/v1/token_security"
RUGCHECK = "https://api.rugcheck.xyz/v1/tokens"

def _truthy_flag(v):
    return str(v).strip().lower() in {"1", "true", "yes"}

def check_security(api, candidate, cfg):
    chain = candidate["chain"]
    token = candidate.get("token_address")
    result = {"status": "unknown", "flags": [], "checks": [], "source": None}
    if not token:
        result["flags"].append("Token address unavailable")
        return result

    if chain in ("ethereum", "base"):
        chain_id = cfg["chains"][chain].get("goplus_chain_id")
        data = api.get_json(f"{GOPLUS}/{chain_id}", params={"contract_addresses": token})
        body = (data or {}).get("result") or {}
        token_data = body.get(token.lower()) or body.get(token) or {}
        if not token_data:
            result["flags"].append("GoPlus security data unavailable")
            return result
        result["source"] = "GoPlus"
        checks = [
            ("is_honeypot", "Possible honeypot"),
            ("cannot_sell_all", "Cannot sell all tokens"),
            ("is_blacklisted", "Blacklist function detected"),
            ("transfer_pausable", "Transfers may be pausable"),
            ("is_mintable", "Mint authority/function detected"),
            ("hidden_owner", "Hidden owner detected"),
            ("selfdestruct", "Self-destruct capability detected"),
            ("owner_change_balance", "Owner may change balances"),
            ("trading_cooldown", "Trading cooldown detected"),
        ]
        for key, label in checks:
            val = token_data.get(key)
            if val is not None:
                result["checks"].append({"check": key, "value": val})
                if _truthy_flag(val):
                    result["flags"].append(label)
        tax_keys = ("buy_tax", "sell_tax")
        for key in tax_keys:
            try:
                tax = float(token_data.get(key) or 0)
                if tax >= 10:
                    result["flags"].append(f"High {key.replace('_', ' ')}: {tax:.1f}%")
            except (TypeError, ValueError):
                pass
        result["status"] = "checked"
        result["holder_count"] = token_data.get("holder_count")
        result["holders"] = token_data.get("holders") or []
        result["owner_address"] = token_data.get("owner_address")
        result["is_open_source"] = token_data.get("is_open_source")
        result["lp_holder"] = token_data.get("lp_holder") or []
        return result

    if chain == "solana":
        data = api.get_json(f"{RUGCHECK}/{quote(token, safe='')}/report/summary")
        if not data:
            result["flags"].append("RugCheck security data unavailable")
            return result
        result["source"] = "RugCheck"
        result["status"] = "checked"
        result["rugcheck_score"] = data.get("score")
        result["rugcheck_level"] = data.get("score_normalised")
        for risk in data.get("risks") or []:
            level = str(risk.get("level", "")).lower()
            name = str(risk.get("name") or risk.get("description") or "Risk reported")
            if level in {"danger", "critical", "high"}:
                result["flags"].append(f"RugCheck {level}: {name}")
        # Summary endpoint may not expose complete holder concentration or authority details.
        result["checks"].append({"check": "rugcheck_summary", "value": "received"})
        return result

    result["flags"].append("Unsupported chain security provider")
    return result

def critical_flags(security):
    critical_words = ("honeypot", "cannot sell", "self-destruct", "change balances",
                      "mint authority", "mintable", "blacklist", "danger:", "critical:")
    return [f for f in security.get("flags", []) if any(w in f.lower() for w in critical_words)]
