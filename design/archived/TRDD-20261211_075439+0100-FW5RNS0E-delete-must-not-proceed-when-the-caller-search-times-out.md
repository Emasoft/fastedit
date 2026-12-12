---
trdd-id: FW5RNS0E
title: Delete must not proceed when the caller search times out
column: complete
status: archived
created: 2026-12-11T07:54:39+0100
updated: 2026-12-12T12:41:40+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-11T07:54:39+0100
implementation-commits: [448c2f1, 2e3871e]
---

# Delete must not proceed when the caller search times out

GitHub issue 65. Make the timeout refuse (with --force as the way out) instead of returning no references.

## Approval log

- 2026-12-11T07:54:39+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-11T08:05:16+0100 — column → dev by main-agent@fastedit.
- 2026-12-12T12:41:40+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## Acceptance checklist

- [x] CLI delete exits 2 with the file unchanged when the caller search times out
- [x] MCP delete refuses with the file unchanged when the caller search times out
- [x] Shipped to main after a full test suite run
