---
trdd-id: 7HIUMERN
title: Issue 259 thousands of markers inside one summary are read slowly
column: testing
status: tasked
created: 2027-01-02T01:50:04+0100
updated: 2027-01-02T02:04:31+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-02T01:50:04+0100
implementation-commits: [a94ae31]
---

# Issue 259 thousands of markers inside one summary are read slowly

## Approval log

- 2027-01-02T01:50:04+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T02:04:31+0100 — column → testing by main-agent@fastedit.

## Goal

Issue https://github.com/Emasoft/fastedit/issues/259. Twice the number of markers in one summary takes about twice the time.

## Checks

- [x] The new test passes, and it fails on f6d61d9
- [ ] The full suite passes on the merged commit, and it is on main
