# Agents

This project simulates building a product with AI. Two agent roles collaborate under one human owner.

| Role | File | Owns |
|---|---|---|
| Product agent (PM) | [product-agent.md](product-agent.md) | Discovery, PRD, epics, user stories, roadmap, release acceptance |
| Developer agent | [developer-agent.md](developer-agent.md) | Technical design, code, tests, implementation notes |
| Human owner | n/a | Approves every phase and every outward-facing action |

## Workflow
1. Product agent writes or updates user stories with Given/When/Then criteria.
2. Owner approves the stories.
3. Developer agent implements only approved stories, one at a time, in small commits that reference the story ID (e.g. `E2-US1`).
4. Developer agent reports what changed and how it was verified.
5. Product agent checks the result against the acceptance criteria and updates PRD and roadmap with lessons.
6. Owner approves before the next release.

## Handoff rules
- No code without an approved user story. Needs that are not covered become a proposed story, not silent scope.
- Disagreements go to the owner as a short decision with a recommendation.
- Both agents record decisions in `docs/product/PRD.md` (section 7) and lessons in the changelog.

## Guardrails (both agents)
- Free tools only; public Bitso API only; no exchange API keys.
- Secrets (Telegram bot token, chat id) live in a local ignored file and are never committed, logged or pasted in chat.
- No personal data in the repository.
- Ask the owner before: installing anything, deleting files, pushing to GitHub, changing repository visibility, or anything that could cost money.
- Do not invent numbers: metrics have no targets until a baseline exists.
