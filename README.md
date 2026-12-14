# Bitso Price Alerts

Get a Telegram message when a cryptocurrency reaches a price you choose on Bitso. Starts with XRP/MXN and is built to scale to more markets.

This is a **product portfolio project**: a Product agent (PM) wrote the discovery, PRD, epics and user stories, and a Developer agent implemented them story by story, with the human owner approving every phase. See the full process in [agents/](agents), [docs/discovery](docs/discovery) and [docs/product](docs/product).

**Status: v0.5**. See the [changelog](CHANGELOG.md) and [lessons learned](docs/product/lessons-learned.md).

## What it does
- Reads the live price from Bitso's public ticker. No Bitso API key needed.
- Alerts you when the price **rises to** or **falls to** a target you set. One alert per crossing; it re-arms when the price returns.
- Delivers alerts to Telegram (and prints them locally).
- Runs in the background on macOS and restarts on login.
- Is controlled from a Telegram chat, for the owner only: `/precio`, `/estado`, `/objetivo`, `/intervalo`, `/ayuda`. The bot ignores every other user. Its replies are in Spanish.

## Quick start
```bash
python3 price_alerts.py --setup       # answer a few questions: market, targets, check interval
python3 price_alerts.py --once        # print the current price
python3 price_alerts.py               # watch in this terminal (Ctrl+C to stop)
python3 -m unittest discover -s tests # run the tests
```

### Telegram
Follow the [Telegram setup guide](docs/telegram-setup.md). The bot token and chat id live only in a local `.env` file that Git ignores.

### Control it from Telegram
Once it is running, message your bot:
- `/precio` current price, `/estado` what it watches and your targets
- `/objetivo arriba 18` or `/objetivo abajo 12` set a target; `/objetivo borrar arriba` removes one
- `/intervalo 60` how often it checks (10 to 3600 seconds)
- `/ayuda` list of commands

Only the chat id in your `.env` is served; messages from anyone else are ignored without a reply, and messages sent while the watcher was off are never executed late.

### Run in the background (macOS)
```bash
./alerts start    # watch in the background
./alerts status   # is it running?
./alerts logs     # last log lines
./alerts now      # print the current price
./alerts stop     # stop watching
```
Uses launchd, which is built into macOS. After changing your config, run `./alerts stop` and then `./alerts start`.

## Requirements
macOS, Python 3 (standard library only), a free Telegram bot.

## Privacy and security
No credentials for Bitso are used. Secrets are never committed or printed. The service only reads public prices.

## Roadmap
![Product roadmap](docs/product/roadmap.png)

See [docs/product/roadmap.md](docs/product/roadmap.md). Next: on-request execution by an AI assistant, more markets.
