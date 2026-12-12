---
trdd-id: ZLP2KUO5
title: Restore Dockerfile parsing on Linux ARM64 installs
column: complete
status: archived
created: 2026-12-02T20:48:00+0100
updated: 2026-12-11T07:45:57+0100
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
- 2026-12-11T07:45:57+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column backburner).

## Pre-push checks

2026-12-10: on the final commit run reports_dev/release/issue62-matrix/run.sh no|yes SHA with MCP_CHECK=1; compare the SWEEP lines (every golden original parsed under the freshly resolved tree-sitter, 0.27.0 on 2026-12-09) with the same sweep on the locked checkout (0.25.2).

## STATE

2026-12-11: shipped in 0.7.0, merge a25a3fc. Containers on 1718602 passed with --all-grammars no and yes (stage names builder and runtime asserted, SWEEP_MATCH 29 files). Mac install keeps tree-sitter-dockerfile 0.2.0. Containment: read-only root, no host binds, writes only to tmpfs of at most 3.25 GB.

## Acceptance checklist done

- [x] Linux ARM64 install without all grammars parses named Dockerfile stages
- [x] Linux ARM64 install with all grammars installs the aggregate pack and GraphQL
- [x] macOS ARM64 keeps the standalone Dockerfile provider
- [x] Test writes bounded and host FastEdit state unchanged
