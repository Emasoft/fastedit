---
trdd-id: SUII0RBM
title: Issue 129 a function replaced in a CRLF file with one stray CR gets LF line ends
column: todo
status: tasked
created: 2026-12-23T19:23:46+0100
updated: 2026-12-23T19:23:46+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T19:23:46+0100
---

# Issue 129 a function replaced in a CRLF file with one stray CR gets LF line ends

GitHub issue 129, https://github.com/Emasoft/fastedit/issues/129

In a file with CRLF line ends and one stray CR the library writes a replaced function with LF line ends. The command line was not tried.

## Acceptance checklist
- [ ] The replaced function gets the line ends of the file, on the command line and in the library.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-23T19:23:46+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
