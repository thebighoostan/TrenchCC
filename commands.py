def process_commands(bot, state):
    if not bot.ready:
        return
    updates = bot.updates(state.get("last_update_id", 0) + 1)
    for update in updates:
        state["last_update_id"] = max(state.get("last_update_id", 0), update.get("update_id", 0))
        msg = update.get("message") or {}
        chat_id = str((msg.get("chat") or {}).get("id", ""))
        # Only accept commands from the configured chat.
        if chat_id != str(bot.chat_id):
            continue
        text = (msg.get("text") or "").strip().split()
        if not text:
            continue
        cmd = text[0].split("@")[0].lower()
        if cmd in ("/start", "/help"):
            bot.send(
                "🛰 TrenchCC commands\n"
                "/status — scanner and paper portfolio\n"
                "/watchlist — latest candidates\n"
                "/paper — open simulated positions\n"
                "/pause — pause new paper entries/entry alerts\n"
                "/resume — resume\n"
                "/scan — next scheduled scan runs normally\n\n"
                "Research/paper trading only. No live trading."
            )
        elif cmd == "/pause":
            state["paused"] = True
            bot.send("⏸ TrenchCC paused: new paper entries and entry alerts are disabled.")
        elif cmd == "/resume":
            state["paused"] = False
            bot.send("▶️ TrenchCC resumed.")
        elif cmd == "/status":
            bot.send(
                f"🛰 TrenchCC status\nPaused: {state.get('paused')}\n"
                f"Tracked: {len(state.get('watchlist', {}))}\n"
                f"Open paper positions: {len(state.get('paper_positions', {}))}\n"
                f"Last scan: {state.get('last_scan') or 'not yet'}"
            )
        elif cmd == "/watchlist":
            rows = list(state.get("watchlist", {}).values())[-12:]
            if not rows:
                bot.send("Watchlist is empty.")
            else:
                lines = ["👀 TrenchCC watchlist"]
                for c in rows:
                    lines.append(f"${c.get('symbol','?')} | {c.get('chain')} | score {c.get('score')} | MC ${c.get('scoring_market_cap_usd') or 0:,.0f}")
                bot.send("\n".join(lines))
        elif cmd == "/paper":
            rows = list(state.get("paper_positions", {}).values())
            if not rows:
                bot.send("No open paper positions.")
            else:
                lines = ["🧪 Open paper positions"]
                for p in rows:
                    lines.append(f"${p['symbol']} | {p['chain']} | entry ${p['entry_price']:.8g} | current ${p['current_price']:.8g} | P/L {p.get('pnl_pct',0):+.2f}%")
                bot.send("\n".join(lines))
        elif cmd == "/scan":
            bot.send("🔎 The next GitHub Actions scan will process the latest pools. GitHub schedule timing is not real-time.")
