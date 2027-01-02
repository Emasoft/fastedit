---
trdd-id: UUVBOVI9
title: Issue 257 edit after the last member of a class leaves a blank line before the closing brace
column: testing
status: tasked
created: 2027-01-02T01:42:36+0100
updated: 2027-01-02T02:48:20+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-02T01:42:36+0100
implementation-commits: [6c8629e]
---

# Issue 257 edit after the last member of a class leaves a blank line before the closing brace

## Approval log

- 2027-01-02T01:42:36+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T02:37:27+0100 — column → testing by main-agent@fastedit.

## Goal

Issue https://github.com/Emasoft/fastedit/issues/257. No empty line before the closing brace when none stood there.

## Checks

- [ ] The new tests pass, the full suite passes on the merged commit, and it is on main

## Result

6c8629e: no blank line is added when the next line closes the block. One that the file has stays.
