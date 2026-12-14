# Telegram setup guide (E3-US3)

You need a Telegram bot of your own. It takes about two minutes and costs nothing.

1. In Telegram, open **@BotFather** (the official one) and send `/newbot`.
2. Choose a display name and a username ending in `bot`.
3. BotFather replies with a **token**. Treat it like a password: never share it, never commit it.
4. Open a chat with your new bot and send it any message (for example "hola"). The bot cannot write to you until you do.
5. Copy `.env.example` to `.env` (git ignores `.env`) and paste your token as `TELEGRAM_BOT_TOKEN`.
6. Run `python3 price_alerts.py --find-chat-id`. It prints your chat id; paste it as `TELEGRAM_CHAT_ID` in `.env`.
7. Run `python3 price_alerts.py --telegram-test`. You should receive a test message.
8. Run `python3 price_alerts.py`. Alerts now appear in the terminal and in Telegram.

If something fails, the error says what to check; the token is never printed.
