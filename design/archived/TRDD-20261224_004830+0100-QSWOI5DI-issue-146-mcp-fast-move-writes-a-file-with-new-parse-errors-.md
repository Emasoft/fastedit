---
trdd-id: QSWOI5DI
title: Issue 146 MCP fast_move writes a file with new parse errors while the command line refuses
column: complete
status: archived
created: 2026-12-24T00:48:30+0100
updated: 2026-12-24T03:07:12+0100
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
implementation-commits: [e3c425a, c8509e9]
---

# Issue 146 MCP fast_move writes a file with new parse errors while the command line refuses

GitHub issue 146, https://github.com/Emasoft/fastedit/issues/146

fast_delete has the same text in its code and must be tried too.

## Acceptance checklist
- [x] If the file parsed before and the result does not, fast_move and fast_delete refuse and leave the file unchanged. A file that was broken before stays editable.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.
- [x] move_symbol refuses when the file had symbols and the result yields none, with a test (a replaced symbol map if no real example is found).

## Approval log

- 2026-12-24T00:48:30+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T02:30:44+0100 — column → dev by main-agent@fastedit. issue 136 is merged
- 2026-12-24T03:07:12+0100 — COMPLETE by main-agent@fastedit. merged with pull request 153, issue 146 closed.

## STATE — 2026-12-24

- Plan: both tools use _refuse_if_edit_broke_parse of the command line. A file that was broken before stays editable. Also here: move_symbol skips its structure check when the result yields no symbols; refuse when there were symbols before and none after.
- Dropped plan: comparing the parse errors before and after the edit (merged_is_acceptable). In 733 generated moves and deletes of intact symbols in broken files it refused 11 harmless ones.
- Final plan: the rule of the command line, refuse only when the file parsed before. A new error in a file that is already broken is written with a warning. The prototype on the move code of pull request 148 gives the same result as that code in 864 generated moves and deletes in broken files.
- The tools read the file once with its encoding and its stat, and the check uses that text. An earlier prototype read the file a second time and had to handle a file that changed in between. Issue 147 needs the same read.
- The 11 edits that the dropped comparison refused were read one by one: each result is exactly the edit that was asked for.
- Merged with pull request 153, issue closed. Full suite 4,348 passed, 0 failed, on 11fe499. The bot reviewed the final version without findings; it answers with a comment, not with a review, when it finds nothing.
