---
trdd-id: ZLP2KUO5
title: Restore Dockerfile parsing on Linux ARM64 installs
column: backburner
status: tasked
created: 2026-12-02T20:48:00+0100
updated: 2026-12-10T11:23:46+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-02T20:48:00+0100
---

# Restore Dockerfile parsing on Linux ARM64 installs

Link: https://github.com/Emasoft/fastedit/issues/62

Problem: both requirements currently select tree-sitter-dockerfile; 0.2.0 has neither a Linux ARM64 wheel nor sdist.

Acceptance checklist:
- A real isolated Linux ARM64 installer with --all-grammars no installs without the aggregate pack and parses named Dockerfile stages offline.
- With --all-grammars yes, the installer installs the aggregate pack and GraphQL, verified by installed metadata instead of exit status.
- The supported macOS ARM64 choice keeps the standalone Dockerfile provider.
- Test/fixture writes are bounded to 4 GB and host FastEdit state remains unchanged.

No provider decision is made in this card.

## Approval log

- 2026-12-02T20:48:00+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Pre-push checks

2026-12-10: on the final commit run reports_dev/release/issue62-matrix/run.sh no|yes SHA with MCP_CHECK=1; compare the SWEEP lines (every golden original parsed under the freshly resolved tree-sitter, 0.27.0 on 2026-12-09) with the same sweep on the locked checkout (0.25.2).
