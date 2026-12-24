---
trdd-id: 76MJBL8Z
title: Issue 162 a batch rename is refused when a file that uses the function has no symbols of its own
column: complete
status: archived
created: 2026-12-24T14:22:50+0100
updated: 2026-12-24T20:31:02+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T14:22:50+0100
implementation-commits: [9311c0e]
---

# Issue 162 a batch rename is refused when a file that uses the function has no symbols of its own

GitHub issue 162, https://github.com/Emasoft/fastedit/issues/162

plan_symbol_rename takes an empty symbol map of the renamed text for a parse error. Compare it with the map of the text before the rename.

## Acceptance checklist
- [x] The three files of the issue are planned, a file that loses its symbols is still refused.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-24T14:22:50+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T19:39:17+0100 — column → dev by main-agent@fastedit. next card, pull request 166 is merged
- 2026-12-24T20:31:02+0100 — COMPLETE by main-agent@fastedit. pull request 168 is merged as 26a14fb, full suite 4,637 passed.
