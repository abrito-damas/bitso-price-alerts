# PRD: Bitso Price Alerts (v1.2)

> **Evidence status:** every user insight here is a hypothesis. No research with real users yet. Data comes from Bitso's public API only. No credentials or personal data in this repository.

## Status (v0.5)
Built and working locally: live XRP/MXN price from Bitso, rise/fall target alerts (one per crossing), Telegram delivery, guided setup, background run on macOS, and control from the owner's Telegram chat (price, status, targets, check interval, command menu; Spanish replies; all other users ignored). See the [changelog](../../CHANGELOG.md) and [lessons learned](lessons-learned.md). Next candidates: running it on request through an AI assistant, more markets, measuring baseline metrics.

## 1. Problem and context
I want to know when a cryptocurrency reaches certain prices on Bitso and be notified through Telegram. Today that means checking an app repeatedly and risking missing the moment.

**Product:** a service that polls live Bitso prices and sends a Telegram alert when a user-defined target is crossed, upward or downward. Starts with XRP/MXN; a market is configuration, not code.

**Current alternative:** Bitso in-app alerts and multi-exchange alert tools. Gaps (Telegram delivery, two-way targets, transparency, zero cost) are unmeasured assumptions.

## 2. Users
| Persona (simulated) | Goal | Frustration | Constraint |
|---|---|---|---|
| Holder who follows XRP | Act at a planned price | Missing the moment | No shared credentials, no paid subscription |

## 3. Goals and metrics (no targets until a baseline exists)
| Goal | Metric | Target |
|---|---|---|
| Timely alerts | Delay between crossing and message | TBD after baseline |
| No noise | Duplicate alerts per crossing | 0 (fixed rule) |
| Reliability | Missed crossings | TBD after baseline |
| Scalability | Effort to add a market | Config change only |

## 4. Scope
**In (MVP):** XRP/MXN; above/below targets; Telegram delivery; runs on a local computer; public API only; English docs.
**Out:** trading, authenticated Bitso access, paid services, mobile app, WebSocket.

## 5. Requirements
Epics and user stories: see [user-stories.md](user-stories.md). Priorities use MoSCoW.

## 6. Risks and open questions
| Risk | Mitigation |
|---|---|
| API rate limits or downtime | One call per interval, retry, log |
| Duplicate alerts | Fire once, re-arm on return |
| Telegram setup friction | Guided setup; token in a local ignored file |
Open: polling interval; one-time vs repeating targets; message format; how targets are edited.

## 7. Decisions
| Decision | Alternative | Reason |
|---|---|---|
| REST polling | WebSocket | Simpler; enough for alerts |
| Markets as config | Hard-coded XRP | Scale without code |
| Secrets in local env file | In repo | Public repository |

## 8. Lifecycle
Discover → Define (this PRD) → Build by user story → Measure → Iterate. Each release updates this PRD and the [roadmap](roadmap.md).
