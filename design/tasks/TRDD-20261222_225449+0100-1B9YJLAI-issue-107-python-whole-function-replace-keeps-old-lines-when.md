---
trdd-id: 1B9YJLAI
title: Issue 107 Python whole-function replace keeps old lines when the last line changes
column: todo
status: tasked
created: 2026-12-22T22:54:49+0100
updated: 2026-12-22T22:54:49+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-22T22:54:49+0100
---

# Issue 107 Python whole-function replace keeps old lines when the last line changes

GitHub issue 107. A Python function has no closing line, so a snippet whose last line is new looks the same as one that only adds lines. Done when the function equals the snippet, or the edit is refused, or the message names the kept lines, with tests.

## Approval log

- 2026-12-22T22:54:49+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
