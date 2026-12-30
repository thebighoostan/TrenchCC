import argparse
import logging
from datetime import datetime, timezone
from pathlib import Path

from trenchcc.config import load_config
from trenchcc.http import API
from trenchcc.discovery import discover_new_pools, enrich_with_dexscreener
from trenchcc.security import check_security
from trenchcc.scoring import score_candidate
from trenchcc.telegram import Telegram
from trenchcc.state import load_state, save_state, utc_now
from trenchcc.commands import process_commands
from trenchcc.paper import open_paper_position, mark_positions

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("trenchcc")

def money(x):
    try: return f"${float(x):,.0f}"
    except Exception: return "unknown"

def alert_text(c, label="PAPER ENTRY CANDIDATE"):
    mc_label = "FDV proxy" if c.get("market_cap_basis") == "fdv_proxy" else "reported MC"
    flags = c.get("flags") or ["No provider-reported flags; not proof of safety"]
    security = c.get("security") or {}
    return (
        f"🛰 TRENCHCC | {label}\n"
        f"${c.get('symbol','UNKNOWN')} — {c.get('name','')}\n"
        f"Chain: {c.get('chain')} | Score: {c.get('score')}/100\n"
        f"Market cap: {money(c.get('scoring_market_cap_usd'))} ({mc_label})\n"
        f"Liquidity: {money(c.get('liquidity_usd') or c.get('gecko_reserve_usd'))}\n"
        f"24h volume: {money(c.get('volume_24h_usd') or c.get('gecko_volume_24h'))}\n"
        f"5m buys/sells: {c.get('buys_5m',0)}/{c.get('sells_5m',0)}\n"
        f"5m price change: {c.get('price_change_5m_pct','n/a')}%\n"
        f"Pool age: {c.get('age_hours','n/a')} hours\n"
        f"Security provider: {security.get('source') or 'unavailable'} ({security.get('status')})\n"
        f"Risk flags: " + "; ".join(flags[:6]) + "\n"
        f"Why surfaced: " + "; ".join(c.get("reasons", [])[:4]) + "\n"
        f"Paper only — no transaction submitted.\n"
        f"{c.get('dex_url') or ''}"
    )

def run():
    cfg = load_config()
    state_path = Path(cfg["_root"]) / cfg["runtime"]["state_file"]
    state = load_state(state_path)
    bot = Telegram(cfg["_telegram_token"], cfg["_telegram_chat_id"])
    process_commands(bot, state)

    api = API(cfg["runtime"]["request_timeout_seconds"])
    try:
        # Refresh open paper positions independently of new-pool discovery.
        # New-pool feeds stop returning older pools, so this prevents stale P/L marks.
        from trenchcc.discovery import DEX
        for position_key, pos in list(state["paper_positions"].items()):
            token = pos.get("token_address")
            chain = pos.get("chain")
            if not token or chain not in cfg["chains"]:
                continue
            market = api.get_json(f"{DEX}/latest/dex/tokens/{token}")
            pairs = (market or {}).get("pairs") or []
            chain_id = cfg["chains"][chain]["dexscreener_chain"]
            pairs = [pair for pair in pairs if pair.get("chainId") == chain_id]
            if pairs:
                pairs.sort(key=lambda pair: float(((pair.get("liquidity") or {}).get("usd") or 0)), reverse=True)
                try:
                    fresh_price = float(pairs[0].get("priceUsd") or 0)
                    if fresh_price > 0:
                        pos["current_price"] = fresh_price
                except (TypeError, ValueError):
                    pass

        candidates = discover_new_pools(api, cfg)
        log.info("Discovered %s pools", len(candidates))
        sent = 0
        seen_this_cycle = set()

        for raw in candidates:
            if sent >= cfg["runtime"]["max_alerts_per_cycle"]:
                break
            c = enrich_with_dexscreener(api, raw)
            token = c.get("token_address")
            if not token or not c.get("price_usd"):
                continue
            key = f"{c['chain']}:{token}"
            if key in seen_this_cycle:
                continue
            seen_this_cycle.add(key)

            # Refresh price for existing paper positions where possible.
            if key in state["paper_positions"]:
                state["paper_positions"][key]["current_price"] = c["price_usd"]

            sec = check_security(api, c, cfg)
            c = score_candidate(c, sec, cfg)
            state["watchlist"][key] = c

            # Bound state growth.
            if len(state["watchlist"]) > 500:
                state["watchlist"] = dict(list(state["watchlist"].items())[-350:])

            # Any newly observed critical warning on an open paper position is reported.
            if key in state["paper_positions"] and c.get("hard_vetoes"):
                marker = f"risk:{key}:{','.join(c['hard_vetoes'][:2])}"
                if not state["signals"].get(marker):
                    bot.send(alert_text(c, "⚠️ PAPER POSITION RISK WARNING"))
                    state["signals"][marker] = utc_now()

            threshold = cfg["scoring"]["min_score"]
            qualified = c["score"] >= threshold and not c["hard_vetoes"]
            signal_key = f"entry:{key}"
            if qualified and not state.get("paused"):
                if signal_key not in state["signals"]:
                    pos = open_paper_position(state, c, cfg)
                    if pos:
                        bot.send(alert_text(c))
                        state["signals"][signal_key] = utc_now()
                        sent += 1

        closed = mark_positions(state, cfg)
        for pos in closed:
            bot.send(
                f"🧪 TRENCHCC PAPER EXIT\n${pos['symbol']} ({pos['chain']})\n"
                f"Reason: {pos['close_reason']}\n"
                f"Paper P/L: {pos.get('pnl_pct',0):+.2f}% "
                f"(${pos.get('realized_pnl_usd',0):+.2f})"
            )

        state["last_scan"] = utc_now()
        save_state(state_path, state)
        log.info("Scan complete. qualified alerts=%s open paper=%s", sent, len(state["paper_positions"]))
        if not bot.ready:
            log.warning("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in GitHub Actions secrets.")
    finally:
        api.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="Run one scan cycle")
    parser.parse_args()
    run()
