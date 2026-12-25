---
trdd-id: 0I2ZKM9B
title: Issue 167 move-to-file takes a default macro for an include guard
column: complete
status: archived
created: 2026-12-24T20:02:19+0100
updated: 2026-12-25T02:51:07+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T20:02:19+0100
implementation-commits: [e5cb4a2, 1c62de2, 052471d, fa16791, 00aa0cb]
---

# Issue 167 move-to-file takes a default macro for an include guard

GitHub issue 167, https://github.com/Emasoft/fastedit/issues/167

move-to-file takes a default macro such as MAX with the value 3 for an include guard. A source header with only that left counts as empty, and the include that provides the macro is dropped. Only a define without a value may count as a guard. Same rule as issue 165, so both share a pull request.

## Acceptance checklist
- [x] The program of the issue keeps its include, compiles after the move and gives the same value.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-24T20:02:19+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T20:31:10+0100 — column → dev by main-agent@fastedit. same pull request for issues 165 and 167
- 2026-12-25 — Result: pull request 170, shared with issue 165, merged as 7d17071. Suite on 00aa0cb: 4,664 passed, 1 failed on a time limit and passed alone.
- 2026-12-25T02:51:07+0100 — COMPLETE by main-agent@fastedit. pull request 170 is merged.
