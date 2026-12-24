---
trdd-id: U22NXAJ8
title: Issue 150 rename-all and fast_rename say a symbol does not occur when the file is Latin-1
column: complete
status: archived
created: 2026-12-24T02:35:27+0100
updated: 2026-12-24T19:38:41+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T02:35:27+0100
implementation-commits: [d628b2a]
---

# Issue 150 rename-all and fast_rename say a symbol does not occur when the file is Latin-1

GitHub issue 150, https://github.com/Emasoft/fastedit/issues/150

## Acceptance checklist
- [x] The examples of the issue give the expected result, on the command line and through the MCP tool.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-24T02:35:27+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T18:43:55+0100 — column → dev by main-agent@fastedit. next card, pull request 164 is merged
- 2026-12-24T19:38:41+0100 — COMPLETE by main-agent@fastedit. pull request 166 is merged.

## STATE — 2026-12-24

- Plan: the helper of issue 152 finds the uses. The rename then works on the decoded text and writes the encoding of the file back. A new name that the encoding does not have is refused.
