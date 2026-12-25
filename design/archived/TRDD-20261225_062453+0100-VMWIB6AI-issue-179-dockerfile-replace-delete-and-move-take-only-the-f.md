---
trdd-id: VMWIB6AI
title: Issue 179 Dockerfile replace, delete and move take only the FROM line of a build stage
column: complete
status: archived
created: 2026-12-25T06:24:53+0100
updated: 2026-12-25T11:45:46+0100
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
implementation-commits: [33b4ebb, c18899c]
---

# Issue 179 Dockerfile replace, delete and move take only the FROM line of a build stage

GitHub issue 179, https://github.com/Emasoft/fastedit/issues/179

The symbol of a build stage is only its FROM instruction, by a decision recorded in the golden case. Replace with a whole stage, delete and move then write a wrong Dockerfile with exit code 0. A prototype that lets the stage go to its last instruction exists; it changes three golden cases and one case of test_b3_symbol_anchoring.py, and it must keep the replace of the FROM line alone working without the model.

## Acceptance checklist
- [x] The examples of the issue are right for replace, delete, move and insert after, for a.dockerfile and a file named Dockerfile, and a snippet of only the FROM line still replaces only that line.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T06:24:53+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25 — Result: merged with pull request 184 (0a6f0e3). Full suite on 234937e: 5,068 passed, 0 failed, 43 skipped, 64 deselected. The example of the issue works on merged main.
- 2026-12-25T11:45:46+0100 — COMPLETE by main-agent@fastedit. Fixed by pull request 184, example of the issue tried on merged main.
