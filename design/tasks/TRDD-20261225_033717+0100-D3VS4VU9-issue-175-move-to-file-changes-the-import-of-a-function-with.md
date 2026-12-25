---
trdd-id: D3VS4VU9
title: Issue 175 move-to-file changes the import of a function with the same name from another module
column: dev
status: tasked
created: 2026-12-25T03:37:17+0100
updated: 2026-12-25T04:23:32+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T03:37:17+0100
---

# Issue 175 move-to-file changes the import of a function with the same name from another module

GitHub issue 175, https://github.com/Emasoft/fastedit/issues/175

An import of a function with the same name from another module is changed to the target. Only an import that leads to the source file may be changed. When that cannot be decided, list the file for manual review. Look at every language whose imports name the symbol.

## Acceptance checklist
- [ ] The examples of the issue keep their import and their result, in Python and TypeScript.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T03:37:17+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T04:23:32+0100 — column → dev by main-agent@fastedit. same pull request as issues 169 and 173
