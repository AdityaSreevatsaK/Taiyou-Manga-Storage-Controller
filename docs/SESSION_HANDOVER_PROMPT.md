# Session handover prompt

Copy the following into a new engineering session and append the specific task. The repository, not this prompt, is the source of truth.

---

Maintain Taiyou Manga Storage Controller (https://github.com/AdityaSreevatsaK/Taiyou-Manga-Storage-Controller), default branch master. Start read-only. Follow current [AGENTS.md](../AGENTS.md), [handbook](REPOSITORY_HANDBOOK.md), [playbook](AI_AGENT_PLAYBOOK.md), [project state](PROJECT_STATE.md), and the relevant contracts. Inspect local status if available, latest remote refs, recent commits, PRs/issues, tests, workflows and actual deployment/operational evidence before making changes. Reconcile contradictions explicitly; do not treat previous sessions or historical data counts as live evidence.

Implement the specified task in a scoped branch/PR. Keep normal CI synthetic and token-free; require all four exact-head matrix jobs before merge. Never expose private media, reports, credentials or personal reading state. No private dataset mutation, environment change or expired batch replay without operation-specific permission and the current guards in AGENTS.md. Maintain stable IDs and original bytes. Check consumer contracts for schema changes. After material changes, synchronise the private Engineering Control Centre through its reviewed PR process.

Report exact source and coordination PRs/commits, CI, verification level, actual private-data impact, blockers, rollback and next safe action. Do not promise background work.

Task: [append specific request]

---
