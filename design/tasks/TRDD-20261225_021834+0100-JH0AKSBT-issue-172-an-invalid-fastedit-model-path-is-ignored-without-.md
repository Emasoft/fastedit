---
trdd-id: JH0AKSBT
title: Issue 172 an invalid FASTEDIT_MODEL_PATH is ignored without a word
column: dev
status: tasked
created: 2026-12-25T02:18:34+0100
updated: 2026-12-25T02:51:13+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T02:18:34+0100
---

# Issue 172 an invalid FASTEDIT_MODEL_PATH is ignored without a word

GitHub issue: see the title.

An invalid FASTEDIT_MODEL_PATH is ignored without a word and another model is used. Report it as an error that names the variable and the path.

## Acceptance checklist
- [ ] A path that does not exist gives an error, and no model is loaded or downloaded.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T02:18:34+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T02:51:13+0100 — column → dev by main-agent@fastedit. next cards, pull request 170 is merged
