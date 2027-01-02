---
trdd-id: YMH0CWI8
title: Issue 253 move-to-file writes an import that cannot be loaded in a folder without .git or pyproject.toml
column: testing
status: tasked
created: 2027-01-02T00:37:37+0100
updated: 2027-01-02T05:33:26+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-02T00:37:37+0100
implementation-commits: [a6a601f]
---

# Issue 253 move-to-file writes an import that cannot be loaded in a folder without .git or pyproject.toml

## Approval log

- 2027-01-02T00:37:37+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T02:37:39+0100 — column → dev by main-agent@fastedit.
- 2027-01-02T05:33:19+0100 — column → testing by main-agent@fastedit.

## Goal

Issue https://github.com/Emasoft/fastedit/issues/253. What it expects holds, and the results of other edits stay the same.

## Checks

- [ ] The new tests pass, and they fail on the code before
- [ ] The full suite passes on the commit that is merged
- [ ] The commit is on main

## Design

Decided on 2027-01-02, before the merge of the agent's fix: without a project marker only the folder above the outermost package is searched. The draft searched the whole current folder, which can hold other projects, and would change their imports.
