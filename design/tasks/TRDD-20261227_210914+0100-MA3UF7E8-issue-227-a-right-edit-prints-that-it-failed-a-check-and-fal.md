---
trdd-id: MA3UF7E8
title: Issue 227 a right edit prints that it failed a check and falls through to the model
column: todo
status: tasked
created: 2026-12-27T21:09:14+0100
updated: 2026-12-27T21:09:14+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T21:09:14+0100
---

# Issue 227 a right edit prints that it failed a check and falls through to the model

GitHub issue Emasoft/fastedit#227.

A right edit prints that the text match failed a check and falls through to the model, although no model is asked.

## Acceptance

- [ ] An edit that succeeds without the model prints no message about an inner step.
- [ ] When the model is asked or the edit is refused, the reason is still printed.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T21:09:14+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
