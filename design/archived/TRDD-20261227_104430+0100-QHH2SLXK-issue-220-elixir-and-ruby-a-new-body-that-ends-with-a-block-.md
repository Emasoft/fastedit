---
trdd-id: QHH2SLXK
title: Issue 220 Elixir and Ruby a new body that ends with a block is not taken as a new body
column: complete
status: archived
created: 2026-12-27T10:44:30+0100
updated: 2027-01-01T14:20:10+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T10:44:30+0100
implementation-commits: [c1f4791]
---

# Issue 220 Elixir and Ruby a new body that ends with a block is not taken as a new body

GitHub issue Emasoft/fastedit#220. Related to TRDD-GZ3UMG53.

## Acceptance

- [x] The body of the issue is read as a new body, and lines sent with the end of the function are read as before.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T10:44:30+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01 — Merged to main with pull request 236 (41c58e3); the examples were run on that commit. Full suite on 437cbf9, the same files: 6,945 passed, 0 failed. Closed by main-agent@fastedit.
- 2027-01-01T14:20:10+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column todo).

## Findings

- 2027-01-01 — c1f4791. Cause: the end of the block was taken for a line of the old body that the snippet repeats. Real model on the final code: all eight new bodies with a block in Ruby and Elixir are written. In Elixir none of these was on ddb983a.
