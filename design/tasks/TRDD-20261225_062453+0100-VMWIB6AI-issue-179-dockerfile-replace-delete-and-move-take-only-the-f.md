---
trdd-id: VMWIB6AI
title: Issue 179 Dockerfile replace, delete and move take only the FROM line of a build stage
column: todo
status: tasked
created: 2026-12-25T06:24:53+0100
updated: 2026-12-25T06:24:53+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T06:24:53+0100
---

# Issue 179 Dockerfile replace, delete and move take only the FROM line of a build stage

GitHub issue 179, https://github.com/Emasoft/fastedit/issues/179

The symbol of a build stage is only its FROM instruction, by a decision recorded in the golden case. Replace with a whole stage, delete and move then write a wrong Dockerfile with exit code 0. A prototype that lets the stage go to its last instruction exists; it changes three golden cases and one case of test_b3_symbol_anchoring.py, and it must keep the replace of the FROM line alone working without the model.

## Acceptance checklist
- [ ] The examples of the issue are right for replace, delete, move and insert after, for a.dockerfile and a file named Dockerfile, and a snippet of only the FROM line still replaces only that line.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T06:24:53+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
