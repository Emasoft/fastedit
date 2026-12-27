---
trdd-id: VKNL61XC
title: Issue 196 a complete function under a new name goes to the merge model in the MCP and batch tools
column: complete
status: archived
created: 2026-12-26T05:08:14+0100
updated: 2026-12-27T03:12:59+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-26T05:08:14+0100
implementation-commits: [4e48400]
---

# Issue 196 a complete function under a new name goes to the merge model in the MCP and batch tools

GitHub issue: https://github.com/Emasoft/fastedit/issues/196

Problem: replacing `a` with one complete function named `b` is written by `fastedit edit` without the model. The library, which the MCP tools, `batch-edit` and `multi-edit` use, asks the merge model. Checked on 95b7cec with the real commands: `edit` writes the JavaScript example with 0 tokens, `batch-edit` stops because no model is installed. Seven languages show the same with a stand-in for the model.

Known so far: the cause is not traced. Letting the parser decide whether the snippet defines the target did not fix the renames and broke two new tests of issues 193 and 194, so that attempt was taken out.

Acceptance:

- [x] One complete definition of the same kind under a new name replaces the old one in the library as with `edit`, in every language with a grammar.
- [x] A snippet with keep-markers, several definitions or another kind behaves as before.
- [x] Tests cover both routes; the comparison on random edits against main shows no lost lines.

## Approval log

- 2026-12-26T05:08:14+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-26T23:02:16+0100 — column → dev by main-agent@fastedit. Work started
- 2026-12-27 — Result: merged in pull request 203 (e621b4a). batch-edit and multi-edit write the example without a model. Full suite on e2dfaa4 5,810 passed, 0 failed.
- 2026-12-27 — Scope of the first box: functions and methods in all 15 languages that have them, 12 with random edits and C++, TSX and Elixir with one example each. Two exceptions go another way. A JavaScript method with its brace on the next line goes to the model, because it can be a new body. An arrow function in a const is refused in the library and has its own issue.
- 2026-12-27T03:12:59+0100 — COMPLETE by main-agent@fastedit. merged in pull request 203, examples checked on main.

## Findings

- 2026-12-26 — The cause is traced; this replaces the paragraph Known so far. Two places in chunked_merge compare the name in the snippet with the old one: the signature step takes a snippet without the old name for a body, and the direct swap accepts only one definition with the old name. In trial copies seven languages are written without the model only when both change. The trial helper counts names and not kinds, so it also let a class replace a Python function, which edit refuses: the rule has to ask for the same kind.
- 2026-12-26 — Solve issue 197 (TRDD-T4KJE56A) before this one or together with it. Otherwise the MCP and batch tools take over its fault.

## Acceptance checklist

- [x] A complete function under a new name is written without the model in the MCP and batch tools.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.
