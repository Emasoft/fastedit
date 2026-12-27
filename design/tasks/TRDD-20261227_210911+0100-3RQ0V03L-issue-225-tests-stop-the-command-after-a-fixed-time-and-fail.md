---
trdd-id: 3RQ0V03L
title: Issue 225 tests stop the command after a fixed time and fail on a busy machine
column: todo
status: tasked
created: 2026-12-27T21:09:11+0100
updated: 2026-12-27T21:09:11+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T21:09:11+0100
---

# Issue 225 tests stop the command after a fixed time and fail on a busy machine

GitHub issue Emasoft/fastedit#225.

Tests that start the command stop it after 30, 60 or 120 seconds, and three of them failed on a busy machine on 2026-12-27.

## Acceptance

- [ ] One shared limit, long enough for a busy machine, stands in all tests that start the command.
- [ ] A command that hangs still ends the test.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T21:09:11+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
