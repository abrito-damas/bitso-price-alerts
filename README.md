# Bitso Price Alerts

Get a Telegram message when a cryptocurrency reaches a price you chose on Bitso. Starting with XRP, designed to scale to more markets.

Status: **building (v0.3)**. A portfolio product built with an AI Product agent and Developer agent. See [docs/discovery](docs/discovery), [docs/product](docs/product) and [agents](agents).

## Quick start
```bash
cp config.example.json config.json      # your markets, targets and check interval
python3 price_alerts.py --once          # current price(s)
python3 price_alerts.py                 # watch and alert (Ctrl+C to stop)
python3 -m unittest discover -s tests   # run the tests
```
Telegram delivery: follow [docs/telegram-setup.md](docs/telegram-setup.md). Secrets live only in a local `.env` file that git ignores.

No API keys for Bitso are needed: the public ticker is used. Python standard library only.
