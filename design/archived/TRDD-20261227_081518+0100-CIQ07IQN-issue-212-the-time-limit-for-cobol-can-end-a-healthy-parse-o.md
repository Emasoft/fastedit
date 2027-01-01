---
trdd-id: CIQ07IQN
title: Issue 212 the time limit for COBOL can end a healthy parse on a busy machine
column: complete
status: archived
created: 2026-12-27T08:15:18+0100
updated: 2027-01-01T13:20:34+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T08:15:18+0100
implementation-commits: [6237c3a, ef8bbd4]
---

# Issue 212 the time limit for COBOL can end a healthy parse on a busy machine

GitHub issue Emasoft/fastedit#212.

## Acceptance

- [x] A slow machine is waited for, and a parse that hangs is still ended.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T08:15:18+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01 — Merged to main with pull request 234 (80f2e43); the examples were run on that commit. Full suite on ddb983a, the same files: 6,590 passed, 0 failed. Closed by main-agent@fastedit.
- 2027-01-01T13:20:34+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column todo).

## Findings

- 2027-01-01 — The limit is processor time now, set by the worker right before the parse. Probe: a limit of 3 seconds ended a parse that hangs after 16 seconds on the clock with 60 busy processes beside it. Only the soft limit is set, because Linux can end a process at its hard limit with SIGKILL. Tried on macOS only; Docker was not running here. Windows keeps the clock.
- 2027-01-01 — A worker that uses no processor time is ended by the clock after 40 times the limit, with an error that says so. A limit that is no whole second is rounded up. None is no limit.
- 2027-01-01 — ef8bbd4: the worker resets SIGXCPU, which it inherits when the program around fastedit ignores or blocks it. Found by the review of pull request 234.
