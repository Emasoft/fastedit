---
trdd-id: 0Z4XIWBY
title: Issue 209 an edit without a target writes the import alone when the merge of the function is refused
column: complete
status: archived
created: 2026-12-27T06:09:57+0100
updated: 2026-12-27T13:53:17+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T06:09:57+0100
implementation-commits: [b31a3c5]
---

# Issue 209 an edit without a target writes the import alone when the merge of the function is refused

GitHub issue Emasoft/fastedit#209. Script that shows it: scripts_dev/fe92/210/imp2.py (not tracked).

## Acceptance

- [x] All of the edit is written or the file stays as it was.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T06:09:57+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 224 (5f8b9e5). Full suite on bfb164f: 6,324 passed, 0 failed. The examples of the issue were checked on main.
- 2026-12-27T13:53:17+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 224, full suite green, examples checked on main.

## STATE

- 2026-12-27: this card also completes box 2 of TRDD-6CRUCN0D. On main (efb73bc) a misplaced line of an edit in several chunks is not written, but the import beside it is. The edit is refused as a whole only with this card.
