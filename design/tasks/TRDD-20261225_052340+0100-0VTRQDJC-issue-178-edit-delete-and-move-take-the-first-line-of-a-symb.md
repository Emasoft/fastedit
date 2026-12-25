---
trdd-id: 0VTRQDJC
title: Issue 178 edit, delete and move take the first line of a symbol for the whole symbol where the language is unknown
column: dev
status: tasked
created: 2026-12-25T05:23:40+0100
updated: 2026-12-25T06:50:15+0100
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
---

# Issue 178 edit, delete and move take the first line of a symbol for the whole symbol where the language is unknown

GitHub issue 178, https://github.com/Emasoft/fastedit/issues/178

In a file whose language has no name in fastedit (GraphQL, a file named Dockerfile, MDX, Makefile, INI sections), edit --replace, delete and move take the first line of a symbol for the whole symbol and write a broken file with exit code 0. The spans come from tldr, which gives line_end = line_start for files it reads as text (Emasoft/tldr-code issue 47).

Decision: a symbol whose end is not known is refused by all commands, with the advice to use --lines. Symbols that are one line by their kind (a key in an INI or properties file) stay usable. .mdx gets the rules that exist for Markdown. What a Dockerfile stage is, is issue 179 (TRDD-VMWIB6AI).

## Acceptance checklist
- [ ] The examples of the issue are refused or right for edit, delete and move, and a key in an INI file is still replaced.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T05:23:40+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
