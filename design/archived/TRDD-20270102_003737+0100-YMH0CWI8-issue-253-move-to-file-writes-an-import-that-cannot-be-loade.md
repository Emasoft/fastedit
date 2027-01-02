---
trdd-id: YMH0CWI8
title: Issue 253 move-to-file writes an import that cannot be loaded in a folder without .git or pyproject.toml
column: complete
status: archived
created: 2027-01-02T00:37:37+0100
updated: 2027-01-02T12:04:25+0100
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
implementation-commits: [a6a601f, e7d8792]
---

# Issue 253 move-to-file writes an import that cannot be loaded in a folder without .git or pyproject.toml

## Approval log

- 2027-01-02T00:37:37+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T02:37:39+0100 — column → dev by main-agent@fastedit.
- 2027-01-02T05:33:19+0100 — column → testing by main-agent@fastedit.
- 2027-01-02T12:04:25+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Goal

Issue https://github.com/Emasoft/fastedit/issues/253. What it expects holds, and the results of other edits stay the same.

## Checks

- [x] The new tests pass, and they fail on the code before
- [x] The full suite passes on the commit that is merged
- [x] The commit is on main

## Design

Decided on 2027-01-02, before the merge of the agent's fix: without a project marker only the folder above the outermost package is searched. The draft searched the whole current folder, which can hold other projects, and would change their imports.

## Execution checks

- 2027-01-02: merged with pull request 266 (merge commit e7d8792, head 7d75eb1, tree of main equal to the tested commit). Full suite on 7d75eb1: 7651 passed, 0 failed. Fourth bot review 5/5 without a finding. Issue replay through the command on 7d75eb1 does what the issue expects.
