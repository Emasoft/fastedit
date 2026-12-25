---
trdd-id: H69OHGHH
title: Issue 183 a keep-marker in a block comment is written as text and the lines it stands for are deleted
column: dev
status: tasked
created: 2026-12-25T08:59:14+0100
updated: 2026-12-25T13:28:52+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T08:59:14+0100
---

# Issue 183 a keep-marker in a block comment is written as text and the lines it stands for are deleted

GitHub issue 183, https://github.com/Emasoft/fastedit/issues/183

The marker forms are #, // and the HTML comment. A block comment, the JSX form and -- are not recognised: the marker is written into the file and the lines it stands for are deleted, with exit code 0.

## Acceptance checklist
- [ ] The example of the issue works or is refused with the right reason.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T08:59:14+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T13:28:52+0100 — column → dev by main-agent@fastedit. Code written, tests running
