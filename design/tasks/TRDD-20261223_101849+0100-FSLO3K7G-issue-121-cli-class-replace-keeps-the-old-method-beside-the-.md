---
trdd-id: FSLO3K7G
title: Issue 121 CLI class replace keeps the old method beside the new one
column: todo
status: tasked
created: 2026-12-23T10:18:49+0100
updated: 2026-12-23T11:06:22+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T10:18:49+0100
---

# Issue 121 CLI class replace keeps the old method beside the new one

GitHub issue 121. On the command line, edit --replace of a class can write a method twice, the old one and the new one, when the snippet lists the members in another order. The text match keeps the lines before its first matching line. Done when such a snippet is written as sent or refused, a snippet with only some members still works as today, with tests in the CLI and a run of all small cases through the CLI route.

## Approval log

- 2026-12-23T10:18:49+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## STATE — 2026-12-23

- Cause confirmed: deterministic_edit returns the duplicate for the example of the issue. It binds the snippet line fb = 1 to line 4 of the class and adds the new method a after it, while the old a before that line stays.
