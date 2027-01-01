---
trdd-id: 3F055FB4
title: Tests of the processor time limit fail on an overloaded machine (issue 244)
column: testing
status: tasked
created: 2027-01-01T19:39:14+0100
updated: 2027-01-01T19:40:22+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-01T19:39:14+0100
implementation-commits: [85612b3]
---

# Tests of the processor time limit fail on an overloaded machine (issue 244)

## Approval log

- 2027-01-01T19:39:14+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Goal

Issue https://github.com/Emasoft/fastedit/issues/244. The tests depend on processor time alone.

## Checks

- [ ] The full suite passes on the commit that is merged
- [ ] The commit is on main
