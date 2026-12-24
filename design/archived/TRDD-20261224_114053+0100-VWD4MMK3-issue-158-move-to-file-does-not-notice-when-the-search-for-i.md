---
trdd-id: VWD4MMK3
title: Issue 158 move-to-file does not notice when the search for imports fails or stops early
column: complete
status: archived
created: 2026-12-24T11:40:53+0100
updated: 2026-12-24T14:34:10+0100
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
implementation-commits: [1ab8c25, 9179840]
---

# Issue 158 move-to-file does not notice when the search for imports fails or stops early

GitHub issue 158, https://github.com/Emasoft/fastedit/issues/158

## Acceptance checklist
- [x] A failed search stops the move, on the command line and through the MCP tool, and no file is changed. rename-all and move-to-file find more than 10,000 uses.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and one pull request closes the issues 152 and 158.

## Approval log

- 2026-12-24T11:40:53+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T12:52:26+0100 — column → dev by main-agent@fastedit. goes with the pull request of issue 152
- 2026-12-24T14:34:10+0100 — COMPLETE by main-agent@fastedit. merged with pull request 160.

## STATE — 2026-12-24

- The issue now covers rename-all too: it renamed only a part of more than 10,000 uses. The limit is 1,000,000. move-to-file uses the strict search with 300 s; languages whose imports name the file do not need it. A path that cannot be read gives a warning. Goes with the pull request of issue 152, whose groups of files are gone again.
- Merged with pull request 160 as ab9f1d5, issue closed. rename-all also left the old name in 19 file types, fixed in 9179840. A batch rename now refuses such files with a wrong reason, that is issue 162.
