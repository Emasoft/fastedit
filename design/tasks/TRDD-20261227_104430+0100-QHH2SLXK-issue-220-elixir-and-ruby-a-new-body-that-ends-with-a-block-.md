---
trdd-id: QHH2SLXK
title: Issue 220 Elixir and Ruby a new body that ends with a block is not taken as a new body
column: todo
status: tasked
created: 2026-12-27T10:44:30+0100
updated: 2027-01-01T13:20:31+0100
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

- [ ] The body of the issue is read as a new body, and lines sent with the end of the function are read as before.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T10:44:30+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Findings

- 2027-01-01 — c1f4791. Cause: the end of the block was taken for a line of the old body that the snippet repeats. Real model on the final code: all eight new bodies with a block in Ruby and Elixir are written. In Elixir none of these was on ddb983a.
