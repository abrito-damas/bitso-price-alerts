#!/usr/bin/env python3
"""Bitso Price Alerts: reads live prices from Bitso's public ticker.

Stories: E1-US1 (read live price, no API key), E1-US2 (markets in config),
E2-US1/US2/US3 (above/below target alerts, fired once per crossing),
E3-US1/US2 (Telegram delivery; secrets only in a local, git-ignored .env file).
Uses only the Python standard library.

Usage:
    python3 price_alerts.py --once          # print current prices and exit
    python3 price_alerts.py                 # live mode: check every poll_seconds (Ctrl+C to stop)
    python3 price_alerts.py --find-chat-id  # after messaging your bot, shows your chat id
    python3 price_alerts.py --telegram-test # sends a test message to your Telegram
    python3 price_alerts.py --setup         # guided questions: market, targets, check interval
    python3 price_alerts.py --config PATH   # use another config file
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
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
    markets = [m.lower() for m in markets]
    poll = cfg.get("poll_seconds", 30)
    if not isinstance(poll, (int, float)) or poll < 10:
        raise ConfigError("'poll_seconds' must be a number >= 10 (be kind to Bitso's rate limit)")
    targets: dict[str, dict[str, float]] = {}
    for book, t in (cfg.get("targets") or {}).items():
        book = book.lower()
        if book not in markets:
            raise ConfigError(f"Target set for '{book}', which is not in 'markets'")
        if not isinstance(t, dict) or not t or set(t) - {"above", "below"}:
            raise ConfigError(f"Targets for '{book}' must use only 'above' and/or 'below'")
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in t.values()):
            raise ConfigError(f"Targets for '{book}' must be numbers")
        if "above" in t and "below" in t and t["below"] >= t["above"]:
            raise ConfigError(f"For '{book}', 'below' must be lower than 'above'")
        targets[book] = {k: float(v) for k, v in t.items()}
    return {"markets": markets, "poll_seconds": poll, "targets": targets}


TELEGRAM_API = "https://api.telegram.org/bot{token}/{method}"


def load_env(path: Path | None = None) -> dict:
    """E3-US2: secrets come from a local .env file (git-ignored) or the environment."""
    path = path or (_HERE / ".env")
    values: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                values[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
        if os.environ.get(k):
            values[k] = os.environ[k]
    return values


def telegram_credentials(env: dict):
    """Return (token, chat_id) or None when Telegram is not configured."""
    token, chat = env.get("TELEGRAM_BOT_TOKEN", ""), env.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat or token.startswith("PASTE_") or chat.startswith("PASTE_"):
        return None
    return token, chat


def _telegram_call(token: str, method: str, payload: dict | None = None,
                   opener=urllib.request.urlopen, timeout: float = 10) -> dict:
    """Call Telegram. Errors never include the token (it is part of the URL)."""
    url = TELEGRAM_API.format(token=token, method=method)
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json", "User-Agent": "bitso-price-alerts/0.1"}
    )
    try:
        with opener(req, timeout=timeout) as resp:
            body = json.load(resp)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Telegram rejected the request (HTTP {exc.code}). Check token and chat id.") from None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise RuntimeError(f"Could not reach Telegram ({type(exc).__name__}).") from None
    if not body.get("ok"):
        raise RuntimeError("Telegram returned an error. Check token and chat id.")
    return body


def send_telegram(token: str, chat_id: str, text: str, opener=urllib.request.urlopen) -> None:
    """E3-US1: deliver an alert to Telegram."""
    _telegram_call(token, "sendMessage", {"chat_id": chat_id, "text": text}, opener=opener)


def find_chat_ids(token: str, opener=urllib.request.urlopen) -> list[str]:
    """Helper for setup: list chat ids of people who messaged the bot."""
    body = _telegram_call(token, "getUpdates", opener=opener)
    ids = []
    for upd in body.get("result", []):
        chat = (upd.get("message") or {}).get("chat") or {}
        if "id" in chat and str(chat["id"]) not in ids:
            ids.append(str(chat["id"]))
    return ids


def make_notifier(env: dict, opener=urllib.request.urlopen, out=print):
    """Print every alert; also send it to Telegram when configured.
    A Telegram failure is logged and never stops the watcher."""
    creds = telegram_credentials(env)

    def notify(message: str) -> None:
        out(message)
        if creds:
            try:
                send_telegram(creds[0], creds[1], message, opener=opener)
            except RuntimeError as exc:
                log.warning("Telegram delivery failed: %s", exc)
    return notify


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


def check_targets(book: str, price: float, targets: dict, fired: set) -> list[str]:
    """E2: return alert messages for a market. Pure logic, tested without network.

    Each target fires once per crossing (E2-US3) and re-arms when the price
    returns to the safe side of it.
    """
    alerts = []
    t = targets.get(book, {})
    for kind in ("above", "below"):
        if kind not in t:
            continue
        crossed = price >= t[kind] if kind == "above" else price <= t[kind]
        key = (book, kind)
        if crossed and key not in fired:
            fired.add(key)
            label = "subida" if kind == "above" else "bajada"
            alerts.append(f"{format_price(book, price)}. Alcanzó tu objetivo de {label}: {t[kind]:,.4f}")
        elif not crossed:
            fired.discard(key)
    return alerts


def run_live(cfg: dict, notify=print, fetch=fetch_price, sleep=time.sleep, max_cycles=None) -> None:
    """Poll forever (or max_cycles for tests). One request per market per interval."""
    fired: set = set()
    cycles = 0
    while max_cycles is None or cycles < max_cycles:
        prices = read_prices(cfg["markets"], fetch=fetch)
        for book, price in prices.items():
            if price is not None:
                for msg in check_targets(book, price, cfg["targets"], fired):
                    notify(f"ALERTA {msg}")
        cycles += 1
        if max_cycles is None or cycles < max_cycles:
            sleep(cfg["poll_seconds"])


def format_price(book: str, price: float | None) -> str:
    base, quote = book.upper().split("_", 1)
    return f"{base}/{quote}: unavailable" if price is None else f"{base}/{quote}: {price:,.4f}"


def _ask(prompt: str, default, parse, input_fn, out) -> object:
    """Ask until the answer is valid. Empty answer keeps the default."""
    while True:
        raw = input_fn(f"{prompt} [{default if default is not None else 'skip'}]: ").strip()
        if not raw:
            return default
        try:
            return parse(raw)
        except ValueError as exc:
            out(f"  {exc}")


def _parse_market(raw: str) -> str:
    raw = raw.lower().strip()
    if len(raw.split("_")) != 2 or not all(raw.split("_")):
        raise ValueError("Use a Bitso book like xrp_mxn")
    return raw


def _parse_price(raw: str) -> float:
    try:
        value = float(raw.replace(",", ""))
    except ValueError:
        raise ValueError("Please type a number, for example 18.5") from None
    if value <= 0:
        raise ValueError("The price must be greater than zero")
    return value


def _parse_seconds(raw: str) -> int:
    try:
        value = int(raw)
    except ValueError:
        raise ValueError("Please type whole seconds, for example 30") from None
    if value < 10:
        raise ValueError("Minimum is 10 seconds, to respect Bitso's rate limit")
    return value


def run_setup(path: Path, input_fn=input, out=print) -> dict:
    """E2-US4: ask the user how they want to be notified and save config.json."""
    out("Bitso Price Alerts setup. Press Enter to keep the value shown in brackets.")
    market = _ask("Market to watch", "xrp_mxn", _parse_market, input_fn, out)
    above = _ask("Alert when the price RISES to (price, or Enter to skip)", None, _parse_price, input_fn, out)
    below = _ask("Alert when the price FALLS to (price, or Enter to skip)", None, _parse_price, input_fn, out)
    while above is not None and below is not None and below >= above:
        out("  The 'falls to' price must be lower than the 'rises to' price. Try again.")
        below = _ask("Alert when the price FALLS to (price, or Enter to skip)", None, _parse_price, input_fn, out)
    seconds = _ask("Check every how many seconds", 30, _parse_seconds, input_fn, out)
    targets = {k: v for k, v in (("above", above), ("below", below)) if v is not None}
    cfg = {"markets": [market], "poll_seconds": seconds}
    if targets:
        cfg["targets"] = {market: targets}
    Path(path).write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    load_config(Path(path))  # final safety check
    out(f"Saved {path}. Start watching with: python3 price_alerts.py")
    return cfg


def telegram_setup_command(env: dict, args, opener=urllib.request.urlopen) -> int:
    token = env.get("TELEGRAM_BOT_TOKEN", "")
    if not token or token.startswith("PASTE_"):
        print("Missing TELEGRAM_BOT_TOKEN. Put it in the .env file (see .env.example).", file=sys.stderr)
        return 2
    try:
        if args.find_chat_id:
            ids = find_chat_ids(token, opener=opener)
            if not ids:
                print("No messages found. Send 'hola' to your bot in Telegram, then run this again.")
                return 1
            print("Your chat id(s): " + ", ".join(ids))
            print("Put the right one in .env as TELEGRAM_CHAT_ID.")
            return 0
        creds = telegram_credentials(env)
        if creds is None:
            print("Missing TELEGRAM_CHAT_ID. Run --find-chat-id first.", file=sys.stderr)
            return 2
        send_telegram(creds[0], creds[1], "Bitso Price Alerts: mensaje de prueba. Telegram está conectado.", opener=opener)
        print("Test message sent. Check Telegram.")
        return 0
    except RuntimeError as exc:
        print(f"Telegram error: {exc}", file=sys.stderr)
        return 1


BOT_HELP = (
    "Comandos:\n"
    "/precio - precio actual\n"
    "/estado - qué vigilo y tus objetivos\n"
    "/objetivo arriba 18 - te aviso cuando el precio suba a 18\n"
    "/objetivo abajo 12 - te aviso cuando el precio baje a 12\n"
    "/objetivo borrar arriba (o abajo) - quita un objetivo\n"
    "/intervalo 60 - cada cuántos segundos reviso (de 10 a 3600)\n"
    "/ayuda - esta lista"
)
_KINDS = {"arriba": "above", "above": "above", "sube": "above",
          "abajo": "below", "below": "below", "baja": "below"}


def save_config(path: Path, cfg: dict) -> None:
    """Persist the current settings so chat changes survive a restart."""
    out = {"markets": cfg["markets"], "poll_seconds": cfg["poll_seconds"]}
    if cfg.get("targets"):
        out["targets"] = cfg["targets"]
    Path(path).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _status_text(cfg: dict) -> str:
    lines = [f"Vigilando cada {cfg['poll_seconds']} segundos."]
    for book in cfg["markets"]:
        t = cfg["targets"].get(book, {})
        up = f"{t['above']:,.4f}" if "above" in t else "ninguno"
        down = f"{t['below']:,.4f}" if "below" in t else "ninguno"
        lines.append(f"{format_price(book, None).split(':')[0]}: sube a {up}, baja a {down}")
    return "\n".join(lines)


def _objective_command(args: list, cfg: dict, path: Path, fired: set) -> str:
    if len(args) < 2:
        return "Usa: /objetivo arriba 18 | /objetivo abajo 12 | /objetivo borrar arriba"
    delete = args[0].lower() in ("borrar", "delete")
    kind = _KINDS.get(args[1 if delete else 0].lower())
    if kind is None:
        return "Usa 'arriba' (sube a) o 'abajo' (baja a)."
    market = cfg["markets"][0]
    rest = args[2:] if delete else args[1:]
    if not delete:
        try:
            value = _parse_price(rest[0])
        except (ValueError, IndexError):
            return "Necesito un precio válido, mayor a cero. Ejemplo: /objetivo arriba 18"
        rest = rest[1:]
    if rest:
        if rest[0].lower() not in cfg["markets"]:
            return f"Mercado desconocido. Vigilo: {', '.join(cfg['markets'])}"
        market = rest[0].lower()
    targets = cfg["targets"].setdefault(market, {})
    if delete:
        targets.pop(kind, None)
        msg = f"Quité el objetivo de {'subida' if kind == 'above' else 'bajada'}."
    else:
        other = targets.get("below" if kind == "above" else "above")
        if other is not None and ((kind == "above" and value <= other) or (kind == "below" and value >= other)):
            return "El precio de bajada debe ser menor que el de subida. No cambié nada."
        targets[kind] = value
        msg = f"Listo. Te aviso cuando el precio {'suba' if kind == 'above' else 'baje'} a {value:,.4f}."
    if not targets:
        cfg["targets"].pop(market, None)
    fired.discard((market, kind))
    save_config(path, cfg)
    return msg + "\n" + _status_text(cfg)


def _interval_command(args: list, cfg: dict, path: Path) -> str:
    """E6-US4: change how often prices are checked, from chat."""
    if not args:
        return f"Reviso cada {cfg['poll_seconds']} segundos. Para cambiarlo: /intervalo 60 (de 10 a 3600)."
    try:
        seconds = int(args[0])
    except ValueError:
        return "Escribe los segundos como número entero. Ejemplo: /intervalo 60"
    if seconds < 10 or seconds > 3600:
        return "El intervalo debe estar entre 10 y 3600 segundos. No cambié nada."
    cfg["poll_seconds"] = seconds
    save_config(path, cfg)
    return f"Listo. Revisaré el precio cada {seconds} segundos."


def handle_command(text: str, cfg: dict, get_prices, path: Path, fired: set):
    """E6: turn a chat message into a reply. Returns None for non-commands."""
    parts = text.strip().split()
    if not parts or not parts[0].startswith("/"):
        return None
    cmd = parts[0].split("@")[0].lower()
    if cmd in ("/start", "/ayuda", "/help"):
        return BOT_HELP
    if cmd in ("/precio", "/price"):
        return "\n".join(format_price(b, pr) for b, pr in get_prices().items())
    if cmd in ("/estado", "/status"):
        return _status_text(cfg)
    if cmd in ("/intervalo", "/interval"):
        return _interval_command(parts[1:], cfg, path)
    if cmd == "/objetivo":
        return _objective_command(parts[1:], cfg, path, fired)
    return "No conozco ese comando.\n" + BOT_HELP


def get_updates(token: str, offset: int | None, opener=urllib.request.urlopen) -> list:
    payload = {"timeout": 0}
    if offset:
        payload["offset"] = offset
    return _telegram_call(token, "getUpdates", payload, opener=opener).get("result", [])


def initial_offset(token: str, opener=urllib.request.urlopen) -> int:
    """Skip messages sent while the watcher was off, so old commands never run late."""
    updates = get_updates(token, None, opener=opener)
    return max((u["update_id"] for u in updates), default=-1) + 1


def poll_messages(token: str, allowed_chat: str, offset: int, opener=urllib.request.urlopen):
    """Return (new_offset, texts). Messages from any chat other than the allowed one are dropped silently."""
    new_offset, texts = offset, []
    for upd in get_updates(token, offset, opener=opener):
        new_offset = max(new_offset, upd["update_id"] + 1)
        msg = upd.get("message") or {}
        chat = str((msg.get("chat") or {}).get("id", ""))
        if chat == str(allowed_chat) and msg.get("text"):
            texts.append(msg["text"])
    return new_offset, texts


BOT_MENU = [
    ("precio", "Ver el precio actual"),
    ("estado", "Ver qué vigilo y tus objetivos"),
    ("objetivo", "Cambiar un objetivo: /objetivo arriba 18"),
    ("intervalo", "Cambiar cada cuántos segundos reviso"),
    ("ayuda", "Ver todos los comandos"),
]


def set_bot_commands(token: str, chat_id: str, opener=urllib.request.urlopen) -> None:
    """E6-US5: fill the '/' menu in Telegram, visible only in the owner's chat."""
    scope = {"type": "chat", "chat_id": int(chat_id) if str(chat_id).lstrip("-").isdigit() else chat_id}
    payload = {"commands": [{"command": c, "description": d} for c, d in BOT_MENU], "scope": scope}
    _telegram_call(token, "setMyCommands", payload, opener=opener)


def run_bot(cfg: dict, env: dict, cfg_path: Path, notify, fetch=fetch_price, sleep=time.sleep,
            now=time.monotonic, opener=urllib.request.urlopen, max_loops=None, tick: float = 3) -> None:
    """Watch prices and answer chat commands from the owner only (allow-list = TELEGRAM_CHAT_ID)."""
    token, chat = telegram_credentials(env)
    fired: set = set()
    offset = None  # unknown until we can safely skip any backlog
    last_check, next_check, loops, failing = 0.0, 0.0, 0, False
    while max_loops is None or loops < max_loops:
        t = now()
        if t >= next_check:
            for book, price in read_prices(cfg["markets"], fetch=fetch).items():
                if price is not None:
                    for msg in check_targets(book, price, cfg["targets"], fired):
                        notify(f"ALERTA {msg}")
            last_check = t
            next_check = t + cfg["poll_seconds"]
        try:
            if offset is None:
                offset, texts = initial_offset(token, opener=opener), []
            else:
                offset, texts = poll_messages(token, chat, offset, opener=opener)
            failing = False
        except RuntimeError as exc:
            if not failing:
                log.warning("Could not read Telegram messages: %s", exc)
            failing, texts = True, []
        for text in texts:
            reply = handle_command(text, cfg, lambda: read_prices(cfg["markets"], fetch=fetch), cfg_path, fired)
            if reply:
                try:
                    send_telegram(token, chat, reply, opener=opener)
                except RuntimeError as exc:
                    log.warning("Telegram reply failed: %s", exc)
        next_check = last_check + cfg["poll_seconds"]  # a new /intervalo applies right away
        loops += 1
        if max_loops is None or loops < max_loops:
            sleep(tick)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--once", action="store_true", help="print current prices and exit")
    ap.add_argument("--telegram-test", action="store_true", help="send a test message to Telegram")
    ap.add_argument("--setup", action="store_true", help="answer a few questions and save config.json")
    ap.add_argument("--find-chat-id", action="store_true", help="show chat ids of people who messaged your bot")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.setup:
        run_setup(_HERE / "config.json")
        return 0
    env = load_env()
    if args.find_chat_id or args.telegram_test:
        return telegram_setup_command(env, args)
    try:
        cfg = load_config(Path(args.config))
    except ConfigError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2
    if not args.once:
        print(f"Watching {', '.join(cfg['markets'])} every {cfg['poll_seconds']}s. Ctrl+C to stop.")
        try:
            if telegram_credentials(env) is None:
                print("Telegram is not configured: alerts will only show here.")
            notifier = make_notifier(env)
            if telegram_credentials(env):
                print("Telegram commands enabled for your chat only. Send /ayuda to your bot.")
                try:
                    set_bot_commands(*telegram_credentials(env))
                except RuntimeError as exc:
                    log.warning("Could not set the Telegram menu: %s", exc)
                run_bot(cfg, env, Path(args.config), notifier)
            else:
                run_live(cfg, notify=notifier)
        except KeyboardInterrupt:
            print("\nStopped.")
        return 0
    prices = read_prices(cfg["markets"])
    for book, price in prices.items():
        print(format_price(book, price))
    return 0 if all(p is not None for p in prices.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
