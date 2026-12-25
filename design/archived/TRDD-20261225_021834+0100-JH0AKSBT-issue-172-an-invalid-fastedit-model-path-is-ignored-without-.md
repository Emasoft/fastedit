---
trdd-id: JH0AKSBT
title: Issue 172 an invalid FASTEDIT_MODEL_PATH is ignored without a word
column: complete
status: archived
created: 2026-12-25T02:18:34+0100
updated: 2026-12-25T04:12:17+0100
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
implementation-commits: [cab99c4, 7cc8498]
---

# Issue 172 an invalid FASTEDIT_MODEL_PATH is ignored without a word

GitHub issue: see the title.

An invalid FASTEDIT_MODEL_PATH is ignored without a word and another model is used. Report it as an error that names the variable and the path.

## Acceptance checklist
- [x] A path that does not exist gives an error, and no model is loaded or downloaded.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T02:18:34+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T02:51:13+0100 — column → dev by main-agent@fastedit. next cards, pull request 170 is merged
- 2026-12-25 — Result: pull request 176, shared because the changelog lines landed in one commit, merged as 0bd90e7. Suite on 7cc8498: 4,685 passed, 0 failed, 43 skipped, 64 deselected.
- 2026-12-25T04:12:17+0100 — COMPLETE by main-agent@fastedit. pull request 176 is merged.
