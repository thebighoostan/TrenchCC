# TrenchCC

Multi-chain early memecoin discovery, risk screening, Telegram alerts, and paper-trading tracker.

**Chains:** Solana, Base, Ethereum  
**Target market cap:** $20,000–$60,000 USD  
**Mode:** Aggressive discovery with hard safety vetoes  
**Runtime:** GitHub Actions scheduled scanner (GitHub-hosted schedule has a practical minimum of 5 minutes; it cannot guarantee 1-minute scans).

> Research and paper-trading software only. Signals are not investment advice, not execution instructions, and not guarantees. Market-cap and security data can be missing, stale, spoofed, or wrong. A clean scan is not proof that a token is safe.

## What it does

- Discovers recently created pools through GeckoTerminal's public API.
- Enriches token/pair data through DexScreener.
- Checks EVM token risks through GoPlus and Solana token risks through RugCheck.
- Applies hard vetoes for known critical risks and scores remaining candidates.
- Sends Telegram alerts for qualifying paper-entry candidates and subsequent risk events.
- Tracks paper positions using simulated entries/exits; it never signs transactions or connects to a wallet.
- Persists state in `data/state.json` via a GitHub Actions commit.

## GitHub setup

1. Create a **private** GitHub repository named `TrenchCC`.
2. Upload the contents of this project to the repository root.
3. In **Settings → Secrets and variables → Actions → New repository secret**, add:
   - `TELEGRAM_BOT_TOKEN`: token from BotFather.
   - `TELEGRAM_CHAT_ID`: your personal chat ID or target group chat ID.
   - Optional `GOPLUS_APP_KEY` and `GOPLUS_APP_SECRET` if you have GoPlus credentials.
4. In **Settings → Actions → General**, allow GitHub Actions to read and write repository contents.
5. Open **Actions**, enable workflows, and run **TrenchCC scanner** manually once.
6. Message your bot with `/start` or `/help`. The scanner checks for commands on each run.

### Important GitHub timing limitation

GitHub Actions scheduled workflows are not a reliable one-minute scheduler. GitHub documents a minimum schedule interval of 5 minutes, and scheduled runs can be delayed or dropped during busy periods. The included workflow uses `*/5 * * * *`. Your requested one-minute target cannot be honestly guaranteed with GitHub Actions alone. A true one-minute always-on service needs a continuously running host or a separate scheduler; this repo intentionally does not depend on Replit or another host.

## Telegram commands

Commands are processed at the next scheduled scan:
- `/help` — command list
- `/status` — scanner and paper portfolio status
- `/watchlist` — latest tracked candidates
- `/paper` — open simulated positions
- `/pause` — pause new paper entries and entry alerts
- `/resume` — resume entries
- `/scan` — request an extra scan on the next workflow run (the normal scan already runs)

## Configuration

Edit `config.yaml`:
- `chains`: networks to scan
- `market_cap_min_usd` / `market_cap_max_usd`: target band
- `min_liquidity_usd`: liquidity floor
- `min_score`: aggressive-mode signal threshold
- `max_open_positions`: paper portfolio limit
- `paper_entry_usd`: simulated position size
- `paper_stop_loss_pct` / `paper_take_profit_pct`: simulated risk controls

Aggressive mode increases discovery and allows lower scores, but **does not bypass hard safety vetoes**.

## Data sources and limitations

- GeckoTerminal public API: new pool discovery. Public API limits and endpoint behavior can change.
- DexScreener API: pair, price, liquidity, volume, and transaction enrichment.
- GoPlus: EVM token security checks. API availability and chain coverage vary.
- RugCheck: Solana token risk report. Coverage and interpretation vary.

If a provider fails, the scanner records an unavailable/unknown check. Unknown is not treated as safe. The scanner may skip an asset when critical security data cannot be obtained. Never interpret missing data as a pass.

Market cap is taken from provider-reported market cap when available, otherwise FDV is used as a clearly marked proxy. FDV is not circulating market cap.

## Local test

Python 3.11+:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# set Telegram credentials in your environment
python main.py --once
```

No private key or wallet connection is required. No live trading is implemented.
