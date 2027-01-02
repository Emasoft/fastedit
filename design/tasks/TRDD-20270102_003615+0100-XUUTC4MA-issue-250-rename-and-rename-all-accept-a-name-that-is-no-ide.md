---
trdd-id: XUUTC4MA
title: Issue 250 rename and rename-all accept a name that is no identifier
column: testing
status: tasked
created: 2027-01-02T00:36:15+0100
updated: 2027-01-02T05:33:24+0100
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
implementation-commits: [a6a601f]
---

# Issue 250 rename and rename-all accept a name that is no identifier

## Approval log

- 2027-01-02T00:36:15+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T02:37:33+0100 — column → dev by main-agent@fastedit.
- 2027-01-02T05:33:15+0100 — column → testing by main-agent@fastedit.

## Goal

Issue https://github.com/Emasoft/fastedit/issues/250. What it expects holds, and the results of other edits stay the same.

## Checks

- [ ] The new tests pass, and they fail on the code before
- [ ] The full suite passes on the commit that is merged
- [ ] The commit is on main
