---
trdd-id: 7HIUMERN
title: Issue 259 thousands of markers inside one summary are read slowly
column: complete
status: archived
created: 2027-01-02T01:50:04+0100
updated: 2027-01-02T03:54:37+0100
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
- 2027-01-02T03:54:37+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Goal

Issue https://github.com/Emasoft/fastedit/issues/259. Twice the number of markers in one summary takes about twice the time.

## Checks

- [x] The new test passes, and it fails on f6d61d9
- [x] The full suite passes on the merged commit, and it is on main

## Result

Merged with pull request 260 as 92f9a4e; main has the same files as 230466e, which passed the full suite (7,249 tests).
