---
trdd-id: ACEJOLTU
title: Issue 117 shared model rare leftovers of the review
column: complete
status: archived
created: 2026-12-23T06:05:26+0100
updated: 2026-12-27T03:09:01+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T06:05:26+0100
implementation-commits: [75a2b8f]
---

# Issue 117 shared model rare leftovers of the review

GitHub issue 117. Stale socket with an unreachable process waits the whole limit; an exception while freeing memory keeps the slot; a cancelled edit in the slot queue keeps a thread busy; two test assertions that cannot fail.

## Approval log

- 2026-12-23T06:05:26+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged in pull request 203 (e621b4a). Two real programs with a long hub path share one process, 1 second instead of 300. Full suite on e2dfaa4 5,810 passed, 0 failed.
- 2026-12-27T03:09:01+0100 — COMPLETE by main-agent@fastedit. merged in pull request 203, examples checked on main.

## Acceptance checklist

- [x] Two programs with a long hub path and different TMPDIR reach one shared process.
- [x] The slot is free after a failed memory release, and a cancelled edit leaves the queue, each with a test that fails on the old code.
- [x] The full suite is green and the issue is closed by a pull request.
