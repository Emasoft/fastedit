---
trdd-id: 1UGPEPFE
title: Issue 230 Scala without the extra loses the first line of the next function
column: todo
status: tasked
created: 2026-12-28T01:16:26+0100
updated: 2026-12-28T01:38:46+0100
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
implementation-commits: [7c5378a]
---

# Issue 230 Scala without the extra loses the first line of the next function

GitHub issue Emasoft/fastedit#230, https://github.com/Emasoft/fastedit/issues/230

Without a grammar the ends come from tldr, and it ends a Scala function without braces in the line of the next definition (Emasoft/tldr-code#50). `delete` and `--replace` took that line, with exit code 0.

## Acceptance

- [ ] An end that cannot be right is not used, and the message says that the end is not known.
- [ ] Measured on real files: every wrong Scala end is refused, and the right ones that are refused are counted.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-28T01:16:26+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Findings

- 2026-12-28 — The end of tldr was compared with that of the grammar. Scala, 61 files of one project: 28 wrong of 458, all refused by 7c5378a, and none of 430 right ones. Lua: none wrong, 0 of 273 right ones refused. Kotlin: none wrong, 2 of 1,177 right ones refused, both with an annotation over several lines.
- 2026-12-28 — OCaml has no judge in fastedit. 35 of 4,928 names are refused there, most of them in lists of val and in groups with let and and. Not checked: whether one of the 4,893 others ends wrong with a last line that stands deeper.
- 2026-12-28 — Not changed: when tldr structure finds nothing, tldr extract gives only first lines, and the end is computed from the next name.
