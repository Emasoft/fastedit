---
trdd-id: Z2E1AR8H
title: Issue 254 move-to-file says nothing about a TypeScript re-export of the moved function
column: testing
status: tasked
created: 2027-01-02T00:38:05+0100
updated: 2027-01-02T05:33:27+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-02T00:38:05+0100
implementation-commits: [a6a601f]
---

# Issue 254 move-to-file says nothing about a TypeScript re-export of the moved function

## Approval log

- 2027-01-02T00:38:05+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T02:37:41+0100 — column → dev by main-agent@fastedit.
- 2027-01-02T05:33:20+0100 — column → testing by main-agent@fastedit.

## Goal

Issue https://github.com/Emasoft/fastedit/issues/254. What it expects holds, and the results of other edits stay the same.

## Checks

- [ ] The new tests pass, and they fail on the code before
- [ ] The full suite passes on the commit that is merged
- [ ] The commit is on main
