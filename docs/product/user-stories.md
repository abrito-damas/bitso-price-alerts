# Epics and user stories (draft v1)

## Epic E1: Live price monitoring
**E1-US1 (Must)** As a holder, I want the service to read the live XRP/MXN price from Bitso, so that alerts use current data.
- Given Bitso is reachable, when a poll runs, then the latest price is read without any API key.
- Given Bitso fails, when a poll runs, then the failure is logged and polling continues.

**E1-US2 (Must)** As an owner, I want markets defined in configuration, so that I can add coins without code changes.
- Given a new market in config, when the service restarts, then it is monitored.
- Given an unknown market, when loading config, then a clear error is shown.

## Epic E2: Target-price alerts
**E2-US1 (Must)** As a holder, I want to set an "above" target, so that I know when the price rises to it.
- Given target above X, when the price is ≥ X, then one alert is sent.
**E2-US2 (Must)** As a holder, I want a "below" target, so that I know when the price falls to it.
- Given target below X, when the price is ≤ X, then one alert is sent.
**E2-US3 (Must)** As a holder, I want no duplicate alerts, so that I am not spammed.
- Given an alert was sent, when the price stays beyond X, then nothing is sent until it returns and crosses again.

**E2-US4 (Should)** As a holder, I want to choose how often the service checks prices, so that I balance speed against noise and API usage.
- Given I am setting up the service, when it starts, then it asks me how often to check (default 30 s, minimum 10 s) and saves my choice.
- Given a value below the minimum, when I enter it, then it is rejected with a clear explanation.
- Given a saved choice, when I edit the config, then the new interval applies on the next start.
- _Status: the config already supports `poll_seconds` (E2 build); the setup question is planned for the first-run setup flow._

## Epic E3: Telegram delivery
**E3-US1 (Must)** As a holder, I want alerts in Telegram, so that I see them on my phone.
- Given a crossing, when the alert fires, then a message shows market, price, target and direction.
**E3-US2 (Must)** As an owner, I want the bot token and chat id kept in a local ignored file, so that secrets never reach GitHub.
- Given the repository, when inspected, then no secret appears.
**E3-US3 (Should)** As a new user, I want a setup guide for creating the bot, so that I can start without experience.

## Epic E4: Operations and agent access
**E4-US1 (Must)** As an owner, I want one command to run the service, so that it is simple to start.
**E4-US2 (Should)** As an owner, I want a one-shot "price now" command, so that I can check on request.
**E4-US3 (Could)** As an owner, I want Duet to run it on request (decided last).

## Epic E5: Documentation and lifecycle
**E5-US1 (Must)** As a portfolio author, I want PRD, roadmap and stories versioned in GitHub, so that the process is visible.
