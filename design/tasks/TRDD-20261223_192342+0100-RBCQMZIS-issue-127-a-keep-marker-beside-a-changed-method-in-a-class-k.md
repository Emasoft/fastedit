---
trdd-id: RBCQMZIS
title: Issue 127 a keep-marker beside a changed method in a class keeps the old lines of the method
column: dev
status: tasked
created: 2026-12-23T19:23:42+0100
updated: 2026-12-25T13:28:49+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T19:23:42+0100
---

# Issue 127 a keep-marker beside a changed method in a class keeps the old lines of the method

GitHub issue 127, https://github.com/Emasoft/fastedit/issues/127

A class snippet with a changed method and a keep-marker is merged by lines on the command line. The old lines of the method stay beside the new ones, or the method is written twice, with exit code 0. The MCP tools refuse a marker beside a method.

## Acceptance checklist
- [ ] Both snippets of the issue replace the method and keep the other members, or are refused with the file unchanged.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-23T19:23:42+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T13:28:49+0100 — column → dev by main-agent@fastedit. Code written, tests running
