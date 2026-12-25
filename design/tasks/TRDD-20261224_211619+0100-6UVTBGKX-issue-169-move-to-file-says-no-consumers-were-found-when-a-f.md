---
trdd-id: 6UVTBGKX
title: Issue 169 move-to-file says no consumers were found when a file needs no change
column: dev
status: tasked
created: 2026-12-24T21:16:19+0100
updated: 2026-12-25T04:12:22+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T21:16:19+0100
---

# Issue 169 move-to-file says no consumers were found when a file needs no change

GitHub issue 169, https://github.com/Emasoft/fastedit/issues/169

The answer of move-to-file says that no consumers were found although a file uses the function and only needs no change. Name such files as unchanged.

## Acceptance checklist
- [ ] The example of the issue names the file, and "no consumers found" only appears when no file uses the function.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-24T21:16:19+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T04:12:22+0100 — column → dev by main-agent@fastedit. next cards, pull request 176 is merged
