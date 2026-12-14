# Changelog

Each release maps to user stories in [docs/product/user-stories.md](docs/product/user-stories.md). The PRD and roadmap are updated after every release.

## v0.5: Control by Telegram chat
- **E6-US1** the bot serves only the owner's chat; other users are ignored without a reply, and messages sent while the watcher was off are skipped.
- **E6-US2** `/precio`, `/estado` and `/ayuda` answer in chat.
- **E6-US3** `/objetivo arriba|abajo N` and `/objetivo borrar ...` change targets from chat, validated and saved.
- **E6-US4** `/intervalo N` changes the check interval (10 to 3600 s) and applies it immediately; replies and alerts are in Spanish.
- **E6-US5** the "/" menu in Telegram lists the commands with Spanish descriptions, only in the owner's chat.
- Tests: 43 passing.

## v0.4: Guided setup and background run
- **E2-US4** `--setup` asks which market, rise/fall targets and check interval (default 30 s, minimum 10 s).
- **E4** `./alerts start|stop|status|logs|now` runs the watcher in the background with macOS launchd: free, nothing to install, restarts on login.
- Tests: 22 passing.

## v0.3: Telegram delivery
- **E3-US1** alerts are sent to Telegram and also printed locally.
- **E3-US2** token and chat id live in a git-ignored `.env`; errors never print the token.
- **E3-US3** [Telegram setup guide](docs/telegram-setup.md), plus `--find-chat-id` and `--telegram-test`.
- Tests: 18 passing.

## v0.2: Target-price alerts
- **E2-US1..3** alert when a price rises to or falls to a target; one alert per crossing, re-armed when the price returns.
- Config validation with clear messages.
- Tests: 11 passing.

## v0.1: Live price and config
- **E1-US1** reads the latest XRP/MXN price from Bitso's public ticker, no API key; failures are logged and do not stop the service.
- **E1-US2** markets come from configuration, not code.
- Tests: 6 passing.

## Discovery and definition
Vision board, value proposition canvas, product analysis, PRD, user stories, roadmap and agent roles (Product and Developer).
