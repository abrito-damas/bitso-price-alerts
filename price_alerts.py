#!/usr/bin/env python3
"""Bitso Price Alerts: reads live prices from Bitso's public ticker.

Stories: E1-US1 (read live price, no API key), E1-US2 (markets in config).
Uses only the Python standard library.

Usage:
    python3 price_alerts.py --once          # print current prices and exit
    python3 price_alerts.py --config PATH   # use another config file
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import urllib.error
import urllib.request
from pathlib import Path

TICKER_URL = "https://api.bitso.com/v3/ticker/?book={book}"
_HERE = Path(__file__).parent
# Use your own config.json (git-ignored) if present, else the example.
DEFAULT_CONFIG = _HERE / "config.json" if (_HERE / "config.json").exists() else _HERE / "config.example.json"
log = logging.getLogger("price_alerts")


class ConfigError(ValueError):
    """The configuration file is missing or invalid."""


def load_config(path: Path) -> dict:
    """E1-US2: markets come from configuration, not code."""
    try:
        cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigError(f"Config file not found: {path}")
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Config file is not valid JSON: {exc}")
    markets = cfg.get("markets")
    if not isinstance(markets, list) or not markets:
        raise ConfigError("Config must contain a non-empty 'markets' list, e.g. [\"xrp_mxn\"]")
    for m in markets:
        if not isinstance(m, str) or "_" not in m:
            raise ConfigError(f"Invalid market '{m}': expected a Bitso book like 'xrp_mxn'")
    return {"markets": [m.lower() for m in markets]}


def fetch_price(book: str, timeout: float = 10, opener=urllib.request.urlopen) -> float:
    """E1-US1: read the latest price from the public API (no key needed)."""
    req = urllib.request.Request(
        TICKER_URL.format(book=book), headers={"User-Agent": "bitso-price-alerts/0.1"}
    )
    with opener(req, timeout=timeout) as resp:
        data = json.load(resp)
    if not data.get("success"):
        raise RuntimeError(f"Bitso returned an error for {book}: {data.get('error')}")
    return float(data["payload"]["last"])


def read_prices(markets: list[str], fetch=fetch_price) -> dict[str, float | None]:
    """Never crash on one failure: log it and keep going (E1-US1 criterion 2)."""
    prices: dict[str, float | None] = {}
    for book in markets:
        try:
            prices[book] = fetch(book)
        except (urllib.error.URLError, OSError, RuntimeError, ValueError, KeyError) as exc:
            log.warning("Could not read %s: %s", book, exc)
            prices[book] = None
    return prices


def format_price(book: str, price: float | None) -> str:
    base, quote = book.upper().split("_", 1)
    return f"{base}/{quote}: unavailable" if price is None else f"{base}/{quote}: {price:,.4f}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--once", action="store_true", help="print current prices and exit")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        cfg = load_config(Path(args.config))
    except ConfigError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2
    prices = read_prices(cfg["markets"])
    for book, price in prices.items():
        print(format_price(book, price))
    return 0 if all(p is not None for p in prices.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
