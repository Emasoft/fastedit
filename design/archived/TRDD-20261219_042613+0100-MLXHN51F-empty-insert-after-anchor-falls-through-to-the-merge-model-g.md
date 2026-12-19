---
trdd-id: MLXHN51F
title: empty --insert-after anchor falls through to the merge model (GitHub issue 88)
column: complete
status: archived
created: 2026-12-19T04:26:13+0100
updated: 2026-12-19T06:13:45+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-19T04:26:13+0100
implementation-commits: [5565d20, 9c77d3f]
---

# empty --insert-after anchor falls through to the merge model (GitHub issue 88)

## Approval log

- 2026-12-19T04:26:13+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-19T05:12:13+0100 — column → testing by main-agent@fastedit.
- 2026-12-19T06:13:45+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Acceptance checklist

- [x] Blank anchors and symbol names are refused before any model load (PR 89, merged as 3a688f2; full suite 3452 passed, 41 skipped)
