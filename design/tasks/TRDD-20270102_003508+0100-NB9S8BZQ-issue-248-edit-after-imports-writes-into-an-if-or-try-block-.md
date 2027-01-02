---
trdd-id: NB9S8BZQ
title: Issue 248 edit --after-imports writes into an if or try block that holds an import
column: dev
status: tasked
created: 2027-01-02T00:35:08+0100
updated: 2027-01-02T02:37:30+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-02T00:35:08+0100
---

# Issue 248 edit --after-imports writes into an if or try block that holds an import

## Approval log

- 2027-01-02T00:35:08+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T02:37:30+0100 — column → dev by main-agent@fastedit.

## Goal

Issue https://github.com/Emasoft/fastedit/issues/248. What it expects holds, and the results of other edits stay the same.

## Checks

- [ ] The new tests pass, and they fail on the code before
- [ ] The full suite passes on the commit that is merged
- [ ] The commit is on main
