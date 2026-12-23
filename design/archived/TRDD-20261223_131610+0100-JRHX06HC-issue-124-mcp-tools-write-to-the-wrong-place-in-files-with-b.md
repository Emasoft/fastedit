---
trdd-id: JRHX06HC
title: Issue 124 MCP tools write to the wrong place in files with bare CR line ends
column: complete
status: archived
created: 2026-12-23T13:16:10+0100
updated: 2026-12-23T21:06:26+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T13:16:10+0100
implementation-commits: [d49f819]
---

# Issue 124 MCP tools write to the wrong place in files with bare CR line ends

GitHub issue 124. The parser does not take a bare CR for a line end. The replace route is fixed with issue 111; after, a snippet with bare CR line ends and other callers of get_ast_map_from_source are open. Done when no route of the library writes to a wrong line in such a file, best in get_ast_map_from_source itself, with tests for replace, after and batch edits.

## Approval log

- 2026-12-23T13:16:10+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-23T19:26:24+0100 — column → dev by main-agent@fastedit.
- 2026-12-23T21:06:26+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## STATE — 2026-12-23

- The command line has the defect too: edit --after goes to the top or does not find the symbol, and a keep-marker edit loses a line end. Cause: the parser and the diff engine do not take a bare CR for a line end. Fix in work: the parser reads a bare CR as LF of the same length, and an edit on a file whose only line end is a bare CR runs on an LF copy and gets its line ends back. Prototype: 0 of 150 results differ from the LF file, 76 before; 25 edits, 12 commands.
- Done: merged with pull request 131 (e7d370a), code commit d49f819. Full suite 4,251 passed, 0 failed. Through fastedit edit 23 of 62 results differed from the LF file before, none after. In a file that mixes line ends the edited function can still get LF: issue 129.

## Acceptance checklist

- [x] an edit on a file with bare CR line ends gives the text of the same edit on the LF file, in the library, in batch edits and on the command line, with tests; one stray CR does not move an edit; full suite passes; the issue is closed by its own pull request
