---
trdd-id: 65JAHOKL
title: Issue 149 move-to-file destroys every non-ASCII character of a Latin-1 file
column: todo
status: tasked
created: 2026-12-24T02:35:26+0100
updated: 2026-12-24T03:00:02+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T02:35:26+0100
---

# Issue 149 move-to-file destroys every non-ASCII character of a Latin-1 file

GitHub issue 149, https://github.com/Emasoft/fastedit/issues/149

## Acceptance checklist
- [ ] The examples of the issue give the expected result, on the command line and through the MCP tool.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by its own pull request.
- [ ] A file that uses the moved symbol and is not UTF-8 is found, or the answer names it. Cause: tldr references leaves such files out.
- [ ] The coding line stays in the source file (issue 151), and a target whose coding line names another encoding than the one to be written is refused. Every new text is checked against its encoding before the first write, and each write gets the stat of its read.
- [ ] Text that is not ASCII is not converted between two files with different encodings, because Latin-1 is only a guess. The coding line of the target is issue 154, missed imports in Latin-1 files are issue 152, issue 155 has the same cause and goes along.

## Approval log

- 2026-12-24T02:35:26+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
