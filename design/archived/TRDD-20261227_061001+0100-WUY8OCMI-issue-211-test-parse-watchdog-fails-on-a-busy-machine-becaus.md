---
trdd-id: WUY8OCMI
title: Issue 211 test_parse_watchdog fails on a busy machine because it limits the total time
column: complete
status: archived
created: 2026-12-27T06:10:01+0100
updated: 2026-12-27T13:53:05+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T06:10:01+0100
implementation-commits: [e36c184]
---

# Issue 211 test_parse_watchdog fails on a busy machine because it limits the total time

GitHub issue Emasoft/fastedit#211.

## Acceptance

- [x] The test tells a hang from a slow machine.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T06:10:01+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 224 (5f8b9e5). Full suite on bfb164f: 6,324 passed, 0 failed. The examples of the issue were checked on main.
- 2026-12-27T13:53:05+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 224, full suite green, examples checked on main.
