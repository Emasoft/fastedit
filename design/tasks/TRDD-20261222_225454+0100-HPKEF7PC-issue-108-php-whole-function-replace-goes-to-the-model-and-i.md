---
trdd-id: HPKEF7PC
title: Issue 108 PHP whole-function replace goes to the model and is refused
column: dev
status: tasked
created: 2026-12-22T22:54:54+0100
updated: 2026-12-26T03:35:39+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-22T22:54:54+0100
---

# Issue 108 PHP whole-function replace goes to the model and is refused

GitHub issue 108. Likely cause, not confirmed: the snippet is parsed without the opening PHP tag, so it is not seen as one complete function. Done when the function equals the snippet without a model call, with tests.

## Approval log

- 2026-12-22T22:54:54+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-26T03:35:39+0100 — column → dev by main-agent@fastedit. Work started
