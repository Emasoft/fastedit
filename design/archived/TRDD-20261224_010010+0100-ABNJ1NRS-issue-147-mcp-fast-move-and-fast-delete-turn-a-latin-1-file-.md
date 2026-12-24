---
trdd-id: ABNJ1NRS
title: Issue 147 MCP fast_move and fast_delete turn a Latin-1 file into UTF-8 without a word
column: complete
status: archived
created: 2026-12-24T01:00:10+0100
updated: 2026-12-24T03:25:30+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T01:00:10+0100
implementation-commits: [ca04ca0]
---

# Issue 147 MCP fast_move and fast_delete turn a Latin-1 file into UTF-8 without a word

GitHub issue 147, https://github.com/Emasoft/fastedit/issues/147

Other MCP tools must be tried with a Latin-1 file too.

## Acceptance checklist
- [x] fast_move and fast_delete keep the encoding of the file, and the other MCP tools that write were tried.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-24T01:00:10+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T03:08:20+0100 — column → dev by main-agent@fastedit. issue 146 is merged
- 2026-12-24T03:25:30+0100 — COMPLETE by main-agent@fastedit. merged with pull request 156, issue 147 closed.

## STATE — 2026-12-24

- Measured: fast_move and fast_delete write UTF-8 for a Latin-1 file, fastedit move and fastedit delete keep Latin-1. Cause: _persist_ast calls _atomic_write without the encoding.
- Prototype ready in scratch: _persist_ast gets the encoding that the tools read. The other MCP tools that write were tried with a Latin-1 file: fast_rename changes nothing (issue 150), fast_move_to_file destroys the text (issue 149). fast_edit was not run, its writes pass the encoding on in the code.
- fast_edit, fast_batch_edit and fast_multi_edit were run on a Latin-1 file and keep it. The encoding is a required parameter of _persist_ast, the rename tools pass UTF-8.
- Merged with pull request 156, issue closed. Full suite 4,354 passed, 0 failed, on 7127dce. The bot reviewed the final version without findings.
