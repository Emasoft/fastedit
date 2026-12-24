---
trdd-id: VWD4MMK3
title: Issue 158 move-to-file does not notice when the search for imports fails or stops early
column: dev
status: tasked
created: 2026-12-24T11:40:53+0100
updated: 2026-12-24T12:52:26+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T11:40:53+0100
---

# Issue 158 move-to-file does not notice when the search for imports fails or stops early

GitHub issue 158, https://github.com/Emasoft/fastedit/issues/158

## Acceptance checklist
- [ ] A failed search stops the move, on the command line and through the MCP tool, and no file is changed. rename-all and move-to-file find more than 10,000 uses.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-24T11:40:53+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T12:52:26+0100 — column → dev by main-agent@fastedit. goes with the pull request of issue 152

## STATE — 2026-12-24

- The issue now covers rename-all too: it renamed only a part of more than 10,000 uses. The limit is 1,000,000. move-to-file uses the strict search with 300 s; languages whose imports name the file do not need it. A path that cannot be read gives a warning. Goes with the pull request of issue 152, whose groups of files are gone again.
