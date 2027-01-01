---
trdd-id: 3RQ0V03L
title: Issue 225 tests stop the command after a fixed time and fail on a busy machine
column: complete
status: archived
created: 2026-12-27T21:09:11+0100
updated: 2027-01-01T12:44:28+0100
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
implementation-commits: [935e88b, 3cb256d]
---

# Issue 225 tests stop the command after a fixed time and fail on a busy machine

GitHub issue Emasoft/fastedit#225.

Tests that start the command stop it after 30, 60 or 120 seconds, and three of them failed on a busy machine on 2026-12-27.

## Acceptance

- [x] One shared limit, long enough for a busy machine, stands in all tests that start the command.
- [x] A command that hangs still ends the test.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T21:09:11+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01 — Merged to main with pull request 231 (efde349); the examples were run on that commit. Full suite on 1a744e6, the same files: 6,515 passed, 0 failed. Closed by main-agent@fastedit.
- 2027-01-01T12:44:28+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column todo).

## Findings

- 2026-12-28 — 935e88b. 155 limits in 90 files. The syntax trees were searched before and after for arguments, defaults, waits and deadlines written by hand. Left: waits for threads inside of the test process, and limits that are tested themselves. A command that sleeps ends its test after the shared limit, tried with 1 second.
- 2026-12-28 — 3cb256d: the first search had taken three waits for killed programs in test_inference_supervision_contract for waits of threads. They use the shared limit now, which makes 158 limits in 91 files. What is tested there, 0.1 seconds, stays.
