# ADR 0004 — Deterministic policy diff
Accepted. Change detection and rule-edit proposals use text diff + number comparison, not an LLM, so results are
reproducible and testable. An LLM summary could be added later as an optional aid; it would still only feed the
human review queue.
