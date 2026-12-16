---
trdd-id: 4BH91PPP
title: create prints a short confirmation instead of the whole new file
column: complete
status: archived
created: 2026-12-16T12:27:57+0100
updated: 2026-12-16T14:11:35+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-16T12:27:57+0100
implementation-commits: [904672d, 2ece170]
---

# create prints a short confirmation instead of the whole new file

GitHub issue 77. fastedit create prints the full content of a new file of 20 lines or fewer, which the caller already holds. Expected output is path and line count only, on the CLI and on any MCP surface with the same echo.

## Approval log

- 2026-12-16T12:27:57+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-16T14:11:35+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## Acceptance checklist

- [x] create prints only its confirmation line for every file type and size
- [x] Released and deployed as 0.7.5, issue reproducer checked on the installed binary
