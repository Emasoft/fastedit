---
trdd-id: T3RH5N7X
title: Issue 173 move-to-file breaks a Python file that uses the function through its module
column: dev
status: tasked
created: 2026-12-25T02:50:26+0100
updated: 2026-12-25T04:12:27+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T02:50:26+0100
---

# Issue 173 move-to-file breaks a Python file that uses the function through its module

GitHub issue 173, https://github.com/Emasoft/fastedit/issues/173

A Python file that uses the moved function through its module (import s, s.a()) breaks after move-to-file, and the answer says that no consumers were found. Change it or list it for manual review. Try the same form in JavaScript, TypeScript and Rust.

## Acceptance checklist
- [ ] The example of the issue works after the move or is listed for manual review.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T02:50:26+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T04:12:27+0100 — column → dev by main-agent@fastedit. next cards, pull request 176 is merged
