---
trdd-id: T4KJE56A
title: Issue 197 edit --replace writes a function under a name that the file already has
column: dev
status: tasked
created: 2026-12-26T06:33:10+0100
updated: 2026-12-26T23:02:14+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-26T06:33:10+0100
---

# Issue 197 edit --replace writes a function under a name that the file already has

GitHub issue 197, https://github.com/Emasoft/fastedit/issues/197

A snippet with one function under another name is taken for a rename without a look at the names of the file. Replacing a with a function b leaves two functions b; replacing a with its own inner function deletes a. Both with exit code 0 on 95b7cec.

## Acceptance checklist
- [ ] Both examples of the issue are refused, and the message names the symbol that the snippet probably means.
- [ ] A language with overloads may still have the same name with other parameters.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-26T06:33:10+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-26T23:02:14+0100 — column → dev by main-agent@fastedit. Work started
