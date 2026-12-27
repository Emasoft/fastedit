---
trdd-id: EJWTCQPU
title: Issue 223 line edits end in a traceback when another program changes the file
column: complete
status: archived
created: 2026-12-27T13:01:11+0100
updated: 2026-12-27T21:11:13+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T13:01:11+0100
implementation-commits: [d6c7f45]
---

# Issue 223 line edits end in a traceback when another program changes the file

GitHub issue Emasoft/fastedit#223.

Five line edits end in a traceback when another program changes the file between the read and the write. The other change is kept.

## Plan

- One place in `main()` turns this error, and the one of issue 218, into one line that starts with Error. Any other error keeps its traceback.

## Acceptance

- [x] All line edits print one line, and the change of the other program is kept.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T13:01:11+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 226 (1998c08). Full suite on 26df68b: 6,371 passed, 0 failed. The examples were checked on main.
- 2026-12-27T21:11:13+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 226, full suite green, examples checked on main.
