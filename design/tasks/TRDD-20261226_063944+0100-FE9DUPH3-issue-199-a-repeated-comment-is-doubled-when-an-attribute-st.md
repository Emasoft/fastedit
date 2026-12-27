---
trdd-id: FE9DUPH3
title: Issue 199 a repeated comment is doubled when an attribute stands between it and the function
column: dev
status: tasked
created: 2026-12-26T06:39:44+0100
updated: 2026-12-26T23:02:19+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-26T06:39:44+0100
---

# Issue 199 a repeated comment is doubled when an attribute stands between it and the function

GitHub issue 199, https://github.com/Emasoft/fastedit/issues/199

The step that removes a repeated comment looks only at the lines right above the function, so a Rust attribute or a Go comment for a tool hides the comment that the file already has.

## Acceptance checklist
- [ ] The Rust and Go examples of the issue have the comment once.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-26T06:39:44+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-26T23:02:19+0100 — column → dev by main-agent@fastedit. Work started
