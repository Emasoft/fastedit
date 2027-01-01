---
trdd-id: 1UGPEPFE
title: Issue 230 Scala without the extra loses the first line of the next function
column: complete
status: archived
created: 2026-12-28T01:16:26+0100
updated: 2027-01-01T12:44:29+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-28T01:16:26+0100
implementation-commits: [7c5378a, 3cb256d]
---

# Issue 230 Scala without the extra loses the first line of the next function

GitHub issue Emasoft/fastedit#230, https://github.com/Emasoft/fastedit/issues/230

Without a grammar the ends come from tldr, and it ends a Scala function without braces in the line of the next definition (Emasoft/tldr-code#50). `delete` and `--replace` took that line, with exit code 0.

## Acceptance

- [x] An end that cannot be right is not used, and the message says that the end is not known.
- [x] Measured on real files: every wrong Scala end is refused, and the right ones that are refused are counted.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-28T01:16:26+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01 — Merged to main with pull request 231 (efde349); the examples were run on that commit. Full suite on 1a744e6, the same files: 6,515 passed, 0 failed. Closed by main-agent@fastedit.
- 2027-01-01T12:44:29+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column todo).

## Findings

- 2026-12-28 — The end of tldr was compared with that of the grammar. Scala, 61 files of one project: 28 wrong of 458, all refused by 7c5378a, and none of 430 right ones. Lua: none wrong, 0 of 273 right ones refused. Kotlin: none wrong, 2 of 1,177 right ones refused, both with an annotation over several lines.
- 2026-12-28 — OCaml has no judge in fastedit. 35 of 4,928 names are refused there, most of them in lists of val and in groups with let and and. Not checked: whether one of the 4,893 others ends wrong with a last line that stands deeper.
- 2026-12-28 — Not changed: when tldr structure finds nothing, tldr extract gives only first lines, and the end is computed from the next name.
- 2026-12-28 — Replaces the numbers above: 457 of the 915 Scala names had no judge, among them all with a comment above. Compared by the line with the name now: 31 wrong ends, all refused, and none of 525 right ones; 359 names are none that fastedit takes as symbols and stay without a judge, 4 of them refused. Lua 0 of 360 and Kotlin 2 of 1,438 right ones refused. Python: 1 text constant whose closing quotes stand behind text is refused.
- 2026-12-28 — 3cb256d: a last line of closing quotes counts as closing.
