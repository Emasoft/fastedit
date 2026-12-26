---
trdd-id: DUZQXQ1E
title: Issue 198 Scala, Lua and other files of the all-grammars extra are edited without their grammar
column: todo
status: tasked
created: 2026-12-26T06:33:14+0100
updated: 2026-12-26T06:33:14+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-26T06:33:14+0100
---

# Issue 198 Scala, Lua and other files of the all-grammars extra are edited without their grammar

GitHub issue 198, https://github.com/Emasoft/fastedit/issues/198

No file extension leads to the languages of the extra. Such a file is edited as text, with the symbols of tldr and without a syntax check. On 3c06c70 a complete new Scala function with a comment above the old one keeps the old lines, with exit code 0.

## Acceptance checklist
- [ ] With the extra installed, the extensions of its languages lead to their grammar.
- [ ] Without it, the user is told that the grammar is missing.
- [ ] The Scala examples of the issue give the expected result, and one replace per language of the extra is tried with the real command.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-26T06:33:14+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
