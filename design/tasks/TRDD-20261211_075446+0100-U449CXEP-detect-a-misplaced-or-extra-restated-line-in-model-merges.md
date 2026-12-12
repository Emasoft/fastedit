---
trdd-id: U449CXEP
title: Detect a misplaced or extra restated line in model merges
column: dev
status: tasked
created: 2026-12-11T07:54:46+0100
updated: 2026-12-11T22:25:53+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-11T07:54:46+0100
implementation-commits: [6a9e2a4, 6789b87]
---

# Detect a misplaced or extra restated line in model merges

GitHub issue 63. Uncovered by the 0.7.0 fan-out guard. Also check whether a failed chunk validation should refuse the whole batch.

## Approval log

- 2026-12-11T07:54:46+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-11T22:25:53+0100 — column → dev by main-agent@fastedit.

## Acceptance checklist

- [x] A batch with failed chunks is refused and names the failed edits (CLI batch-edit, multi-edit, MCP batch tools)
- [x] MCP multi-edit refuses only the failed file and still reports files already written
- [ ] A single misplaced line, or one extra copy of a restated line, is detected
- [ ] Shipped in a release after the full test suite
