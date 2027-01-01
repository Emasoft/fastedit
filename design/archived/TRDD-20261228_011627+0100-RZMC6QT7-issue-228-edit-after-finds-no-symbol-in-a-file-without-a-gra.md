---
trdd-id: RZMC6QT7
title: Issue 228 edit --after finds no symbol in a file without a grammar
column: complete
status: archived
created: 2026-12-28T01:16:27+0100
updated: 2027-01-01T12:44:28+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-28T01:16:27+0100
implementation-commits: [db45e15, 3cb256d]
---

# Issue 228 edit --after finds no symbol in a file without a grammar

GitHub issue Emasoft/fastedit#228, https://github.com/Emasoft/fastedit/issues/228

`delete`, `move` and `--replace` ask tldr when fastedit has no grammar for the file. `--after` does not. In an OCaml file it answers `Error: Symbol 'z' not found in b.ml. Available: []`, while `delete z` works.

## Acceptance

- [x] The new lines go below the symbol when its end is known; otherwise the message is that of `delete`.
- [x] In a batch the lines of the earlier edits count.
- [x] When tldr gives no answer, the message says so.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-28T01:16:27+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01 — Merged to main with pull request 231 (efde349); the examples were run on that commit. Full suite on 1a744e6, the same files: 6,515 passed, 0 failed. Closed by main-agent@fastedit.
- 2027-01-01T12:44:28+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column todo).

## Findings

- 2026-12-28 — db45e15. Tried with the command: OCaml works; an INI section and an R function get the message of delete; Haskell and Dart still answer that the name does not exist, because tldr gives no names there. The batch command and the MCP tool go through the same code. The replace of batch-edit in an OCaml file goes to the merge model, as before.
- 2026-12-28 — 3cb256d: when the copy of the text cannot be written, the edit is refused. Before, tldr read the file on the disk instead. Haskell and Dart were tried again on that code: the name does not exist, file unchanged.
