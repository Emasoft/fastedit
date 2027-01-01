---
trdd-id: TL0OWQ6K
title: A Scala function with = { is refused as one expression (issue 237)
column: complete
status: archived
created: 2027-01-01T14:49:35+0100
updated: 2027-01-01T14:50:04+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-01T14:49:35+0100
implementation-commits: [2692095]
---

# A Scala function with = { is refused as one expression (issue 237)

## Approval log

- 2027-01-01T14:49:35+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01T14:53:00+0100 — Closed by main-agent@fastedit under the user's order of 2027-01-01 (check the issues open on Emasoft/fastedit and fix them all). Merged with pull request 236, and GitHub issue 237 is closed.
- 2027-01-01T14:50:04+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Goal

Issue https://github.com/Emasoft/fastedit/issues/237. A Scala function with braces after the = takes its new body in the MCP tools, batch-edit and multi-edit.
This card was made after the work. The change was recorded only in the card of issue 210, TRDD-GZ3UMG53.

## Checks

- [x] The change and its tests are on main: commit 2692095, pull request 236
- [x] The full suite passed on the merged commit 437cbf9: 6,945 passed, 0 failed
- [x] The example of the issue is right on the code of main
