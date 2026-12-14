# Vision Board: Bitso Price Alerts (draft v1)

> **Evidence status:** hypotheses only. No research with real users yet. Data source: Bitso's public API. No personal data or credentials appear in this repository.

## Vision
Never miss a price you care about: get a Telegram message the moment a Bitso market reaches the level you chose, without watching a screen.

## Target group
Individual crypto holders and traders in Mexico who use Bitso, follow a few assets (starting with XRP), and have a price in mind for buying or selling.

## Needs
- Know when a price is reached, in either direction (rises above or falls below).
- Be notified on a channel they already use (Telegram).
- Not stare at charts or refresh apps.
- Stay in control: no exchange credentials shared, no paid subscription.

## Product
A small service that polls live prices from Bitso's public ticker and sends a Telegram alert when a user-defined target is crossed. Built to scale from one market (XRP/MXN) to many.

## Business goals (portfolio and learning)
- Demonstrate an end-to-end product lifecycle: discovery, PRD, roadmap, delivery, iteration.
- Demonstrate AI-assisted product work with separate Product and Developer agent roles.
- Run at zero extra cost on the owner's own machine.

## Success indicators (no numeric targets until a baseline exists)
Alert delay after a crossing; duplicate alerts (target: zero); missed crossings; effort to add a new market.

## Key assumptions to validate
1. People prefer push alerts over checking manually.
2. Target-crossing alerts are more useful than constant price streams.
3. Telegram is an acceptable channel.
4. Polling every N seconds is fast enough.
