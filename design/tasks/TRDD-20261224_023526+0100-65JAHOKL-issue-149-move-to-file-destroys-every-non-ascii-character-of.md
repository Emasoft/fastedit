---
trdd-id: 65JAHOKL
title: Issue 149 move-to-file destroys every non-ASCII character of a Latin-1 file
column: dev
status: tasked
created: 2026-12-24T02:35:26+0100
updated: 2026-12-24T03:25:32+0100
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
- [ ] The full suite is green and one pull request closes the issues 149, 151 and 155.
- [ ] The coding line and other header lines stay in the source file (issue 151, same pull request), because a source that keeps its Latin-1 bytes cannot be read without that line.
- [ ] Every new text is checked against its encoding, and every file against the stat of its read, before the first write. The target is written first and the source last.
- [ ] Text that is not ASCII is not converted between two files with different encodings, because Latin-1 is only a guess. The coding line of the target is issue 154, missed imports in Latin-1 files are issue 152, issue 155 has the same cause and goes along.

## Approval log

- 2026-12-24T02:35:26+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T03:25:32+0100 — column → dev by main-agent@fastedit. issue 147 is merged
