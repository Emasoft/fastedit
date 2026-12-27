---
trdd-id: RVHM6Z9X
title: Issue 161 move-to-file does not say when the source or the target file lacks a name after the move
column: complete
status: archived
created: 2026-12-24T14:03:34+0100
updated: 2026-12-27T13:53:00+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T14:03:34+0100
implementation-commits: [853fe1a]
---

# Issue 161 move-to-file does not say when the source or the target file lacks a name after the move

GitHub issue 161, https://github.com/Emasoft/fastedit/issues/161

Three cases in Python that end in a NameError after the move, exit code 0 and no warning:
- a function that stays in the source calls the moved one,
- the moved function calls one that stays,
- the moved function uses an import of the source.

## Acceptance checklist
- [x] Each of the three cases runs after the move, or the answer names the missing name and the file, on the command line and through the MCP tool.
- [x] A test fails on the code before the change and passes after it. Languages besides Python were tried or are named as a limit.
- [x] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-24T14:03:34+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 224 (5f8b9e5). Full suite on bfb164f: 6,324 passed, 0 failed. The examples of the issue were checked on main.
- 2026-12-27T13:53:00+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 224, full suite green, examples checked on main.
