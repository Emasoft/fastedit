---
trdd-id: W2TJNJJQ
title: Issue 128 replacing a TOML table removes the blank line before the next table
column: todo
status: tasked
created: 2026-12-23T19:23:44+0100
updated: 2026-12-23T19:23:44+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T19:23:44+0100
---

# Issue 128 replacing a TOML table removes the blank line before the next table

GitHub issue 128, https://github.com/Emasoft/fastedit/issues/128

The line range of a table takes in the blank line below it, and the whole range is swapped. That is the likely cause, not traced. Other formats whose sections take in the blank lines below them, such as Markdown, must be tried too.

## Acceptance checklist
- [ ] The blank line before the next table stays, on the command line and in the library.
- [ ] The other formats with sections were tried and the result is noted here.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-23T19:23:44+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
