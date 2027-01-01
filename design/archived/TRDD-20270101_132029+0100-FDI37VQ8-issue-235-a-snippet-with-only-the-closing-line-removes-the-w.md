---
trdd-id: FDI37VQ8
title: Issue 235 a snippet with only the closing line removes the whole body
column: complete
status: archived
created: 2027-01-01T13:20:29+0100
updated: 2027-01-01T14:20:13+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-01T13:20:29+0100
implementation-commits: [c1f4791]
---

# Issue 235 a snippet with only the closing line removes the whole body

GitHub issue Emasoft/fastedit#235. Found while working on TRDD-GZ3UMG53.

## Acceptance

- [x] Such a snippet is refused and the file stays as it is.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2027-01-01T13:20:29+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01 — Merged to main with pull request 236 (41c58e3); the examples were run on that commit. Full suite on 437cbf9, the same files: 6,945 passed, 0 failed. Closed by main-agent@fastedit.
- 2027-01-01T14:20:13+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column todo).

## Findings

- 2027-01-01 — c1f4791: refused, with the way to empty a function.
