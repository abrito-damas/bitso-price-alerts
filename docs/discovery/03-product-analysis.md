# Product Analysis (draft v1)

## 1. Problem statement
I want to know when a cryptocurrency reaches certain prices on Bitso and be notified through Telegram.

## 2. Users and context
Primary persona (simulated): a holder who follows XRP/MXN, keeps buy and sell levels in mind, uses Telegram daily, and will not share exchange credentials.

## 3. Market and alternatives
Existing alerts exist in Bitso's app and in multi-exchange tools. Gaps to test: delivery on Telegram, two-way targets per market, transparency, and no cost. Competitive research has not been done yet; to complete in phase 2.

## 4. Opportunity
Low-cost, low-risk product with a clear user job. As a portfolio piece it shows the full lifecycle on a small, shippable scope.

## 5. Constraints
- Free tools only; runs on the owner's local computer; no paid subscription.
- Public Bitso API only (rate limits apply); no API keys.
- Secrets (Telegram token, chat id) are never committed.
- Everything documented in GitHub, in English.

## 6. Scope direction
- **MVP:** XRP/MXN, alert when price rises above or falls below a target, Telegram delivery.
- **Designed for scale:** a market is configuration, not code.
- **Later:** more markets, percent-move alerts, quiet hours, background service, WebSocket.

## 7. Risks
| Risk | Mitigation |
|---|---|
| API rate limits or downtime | One call per interval; retry; log failures |
| Duplicate or noisy alerts | Fire once per crossing; re-arm when price returns |
| Telegram setup friction | Step-by-step guide; token kept in local env file |
| Scope creep | Roadmap with explicit non-goals |

## 8. Operating model (AI simulation)
- **Product agent:** acts as PM. Owns epics, user stories with acceptance criteria, PRD and roadmap.
- **Developer agent:** implements only what approved user stories say; proposes technical tasks; asks before installing, deleting or pushing.
- **Human owner:** approves each phase before execution.

## 9. Open questions
1. Polling interval (proposal: 30–60 s).
2. Targets: one-time or repeating?
3. Alert message format and language.
4. How targets are edited (config file vs. Telegram commands).
5. How Duet will run it (decided last).
