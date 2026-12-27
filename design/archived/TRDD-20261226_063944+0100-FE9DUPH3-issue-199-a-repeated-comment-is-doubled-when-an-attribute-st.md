---
trdd-id: FE9DUPH3
title: Issue 199 a repeated comment is doubled when an attribute stands between it and the function
column: complete
status: archived
created: 2026-12-26T06:39:44+0100
updated: 2026-12-27T03:10:55+0100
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
implementation-commits: [e890930]
---

# Issue 199 a repeated comment is doubled when an attribute stands between it and the function

GitHub issue 199, https://github.com/Emasoft/fastedit/issues/199

The step that removes a repeated comment looks only at the lines right above the function, so a Rust attribute or a Go comment for a tool hides the comment that the file already has.

## Acceptance checklist
- [x] The Rust and Go examples of the issue have the comment once.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-26T06:39:44+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-26T23:02:19+0100 — column → dev by main-agent@fastedit. Work started
- 2026-12-27 — Result: merged in pull request 203 (e621b4a). The Rust and Go examples keep one comment. Full suite on e2dfaa4 5,810 passed, 0 failed.
- 2026-12-27T03:10:55+0100 — COMPLETE by main-agent@fastedit. merged in pull request 203, examples checked on main.
