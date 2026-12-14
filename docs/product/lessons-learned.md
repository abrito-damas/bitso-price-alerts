# Lessons learned (v0.1 to v0.4)

> Evidence status: single-user, self-observed. These are hypotheses for further validation, not research findings.

## Product
- **The core job worked end to end.** A real XRP/MXN target crossing produced a Telegram message from a background process. Latency, noise and missed-crossing metrics are still unmeasured, because no baseline run has been done yet.
- **A user request reshaped scope mid-build.** "Let the user choose how often to check" became story E2-US4 and a guided `--setup`, which shows the value of keeping the backlog open between releases.
- **Validation caught real mistakes.** In the first real setup, a "falls to" price above the "rises to" price was rejected with a clear message.
- **A new need appeared at the end.** The user wants the bot to answer messages (for example `/price`). It is recorded as a backlog story, not squeezed into this release.

## Working with AI agents
- Splitting roles (Product agent writes stories and acceptance criteria; Developer agent implements them) kept scope small: nothing was coded without an approved story.
- Approval gates before every outward action (commit, push, publish) kept the owner in control.
- Secrets handling was designed in from the first Telegram story: the token never entered chat, code or Git.
- Tests per acceptance criterion made each release verifiable before the owner tried it by hand.

## Open questions
- Is one-way notification enough, or is two-way chat (story B) the real need?
- What is a good default check interval once real usage data exists?
- How noisy are alerts in practice at typical targets?
