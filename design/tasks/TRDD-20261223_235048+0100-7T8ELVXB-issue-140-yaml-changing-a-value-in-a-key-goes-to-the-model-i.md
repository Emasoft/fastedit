---
trdd-id: 7T8ELVXB
title: Issue 140 YAML changing a value in a key goes to the model in the library while the command line writes it
column: todo
status: tasked
created: 2026-12-23T23:50:48+0100
updated: 2026-12-23T23:50:48+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T23:50:48+0100
---

# Issue 140 YAML changing a value in a key goes to the model in the library while the command line writes it

GitHub issue 140, https://github.com/Emasoft/fastedit/issues/140

The library route passes the edit to the model, the command line swaps the key. TOML, CSS and JSON are written by the library. The cause is not traced.

## Acceptance checklist
- [ ] The example is written without the model in the library, and an edit that leaves out a line of the key is still not swapped without a word.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-23T23:50:48+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
