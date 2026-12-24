---
trdd-id: 1WSL77LD
title: Issue 151 move-to-file takes the shebang and coding line of the source file along
column: complete
status: archived
created: 2026-12-24T02:49:07+0100
updated: 2026-12-24T11:40:36+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T02:49:07+0100
implementation-commits: [9f9c33d, ce1ea8b, 1b8f37c]
---

# Issue 151 move-to-file takes the shebang and coding line of the source file along

GitHub issue 151, https://github.com/Emasoft/fastedit/issues/151

## Acceptance checklist
- [x] The examples of the issue give the expected result, on the command line and through the MCP tool.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by the pull request of issue 149.

## Approval log

- 2026-12-24T02:49:07+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T11:01:02+0100 — column → dev by main-agent@fastedit. fixed in pull request 157
- 2026-12-24T11:40:36+0100 — COMPLETE by main-agent@fastedit. merged with pull request 157.

## STATE — 2026-12-24

- Goes with the pull request of issue 149, together with issue 155: a source that keeps its Latin-1 bytes cannot be read without its coding line. The header lines are declared per language family; an encoding line counts only in the first two lines and with a real encoding name, as in PEP 263.
- Merged with pull request 157. Commits 9f9c33d, ce1ea8b (blank first line, found by the bot) and 1b8f37c (indented coding line).
