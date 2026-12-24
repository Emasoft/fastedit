---
trdd-id: QSWOI5DI
title: Issue 146 MCP fast_move writes a file with new parse errors while the command line refuses
column: todo
status: tasked
created: 2026-12-24T00:48:30+0100
updated: 2026-12-24T01:38:53+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T00:48:30+0100
---

# Issue 146 MCP fast_move writes a file with new parse errors while the command line refuses

GitHub issue 146, https://github.com/Emasoft/fastedit/issues/146

fast_delete has the same text in its code and must be tried too.

## Acceptance checklist
- [ ] If the file parsed before and the result does not, fast_move and fast_delete refuse and leave the file unchanged. A file that was broken before stays editable.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by its own pull request.
- [ ] move_symbol refuses when the file had symbols and the result yields none, with a test (a replaced symbol map if no real example is found).

## Approval log

- 2026-12-24T00:48:30+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## STATE — 2026-12-24

- Plan: both tools use _refuse_if_edit_broke_parse of the command line. A file that was broken before stays editable. Also here: move_symbol skips its structure check when the result yields no symbols; refuse when there were symbols before and none after.
- Dropped plan: comparing the parse errors before and after the edit (merged_is_acceptable). In 733 generated moves and deletes of intact symbols in broken files it refused 11 harmless ones.
- Final plan: the rule of the command line, refuse only when the file parsed before. A new error in a file that is already broken is written with a warning. The prototype on the move code of pull request 148 gives the same result as that code in 864 generated moves and deletes in broken files.
