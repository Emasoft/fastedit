---
trdd-id: XUUTC4MA
title: Issue 250 rename and rename-all accept a name that is no identifier
column: complete
status: archived
created: 2027-01-02T00:36:15+0100
updated: 2027-01-02T12:04:09+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-02T00:36:15+0100
implementation-commits: [a6a601f, d2849eb, e7d8792]
---

# Issue 250 rename and rename-all accept a name that is no identifier

## Approval log

- 2027-01-02T00:36:15+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T02:37:33+0100 — column → dev by main-agent@fastedit.
- 2027-01-02T05:33:15+0100 — column → testing by main-agent@fastedit.
- 2027-01-02T12:04:09+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Goal

Issue https://github.com/Emasoft/fastedit/issues/250. What it expects holds, and the results of other edits stay the same.

## Checks

- [x] The new tests pass, and they fail on the code before
- [x] The full suite passes on the commit that is merged
- [x] The commit is on main

## Execution checks

- 2027-01-02: merged with pull request 266 (merge commit e7d8792, head 7d75eb1, tree of main equal to the tested commit). Full suite on 7d75eb1: 7651 passed, 0 failed. Fourth bot review 5/5 without a finding. Issue replay through the command on 7d75eb1 does what the issue expects.
