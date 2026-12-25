---
trdd-id: 0VTRQDJC
title: Issue 178 edit, delete and move take the first line of a symbol for the whole symbol where the language is unknown
column: complete
status: archived
created: 2026-12-25T05:23:40+0100
updated: 2026-12-25T08:31:32+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T05:23:40+0100
implementation-commits: [f1cf608, 2e63889, f93e453]
---

# Issue 178 edit, delete and move take the first line of a symbol for the whole symbol where the language is unknown

GitHub issue 178, https://github.com/Emasoft/fastedit/issues/178

In a file whose language has no name in fastedit (GraphQL, a file named Dockerfile, MDX, Makefile, INI sections), edit --replace, delete and move take the first line of a symbol for the whole symbol and write a broken file with exit code 0. The spans come from tldr, which gives line_end = line_start for files it reads as text (Emasoft/tldr-code issue 47).

Decision: a symbol whose end is not known is refused by all commands, with the advice to use --lines. Symbols that are one line by their kind (a key in an INI or properties file) stay usable. .mdx gets the rules that exist for Markdown. What a Dockerfile stage is, is issue 179 (TRDD-VMWIB6AI).

## Acceptance checklist
- [x] The examples of the issue are refused or right for edit, delete and move, and a key in an INI file is still replaced.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T05:23:40+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25 — Result: merged with pull request 181 (c2feedc). The examples are refused for edit, delete and move, on main. Full suite on f93e453: 4,909 passed, 0 failed, 43 skipped, 64 deselected.
- 2026-12-25T08:31:32+0100 — COMPLETE by main-agent@fastedit. Merged in pull request 181, suite green, issue closed.
