---
trdd-id: JZROJADN
title: Misplaced-line check drops the anchor beyond a single keep-marker
column: complete
status: archived
created: 2026-12-16T17:13:25+0100
updated: 2026-12-16T23:22:00+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-16T17:13:25+0100
implementation-commits: [2f4f945, b691cfb]
---

# Misplaced-line check drops the anchor beyond a single keep-marker

GitHub issue 63, reopened. Regression in 0.7.5: with a keep-marker on one side of a new snippet line, the anchor beyond the marker is ignored and a misplaced line is accepted. Follow-up to archived card L115B71P, whose batch path test was also missing.

## Approval log

- 2026-12-16T17:13:25+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-16T23:22:00+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## Acceptance checklist

- [x] Regression tests for a marker before and a marker after the new line, and a batch path test
- [x] Full suite with no failures and real-model tier pass on the release head
- [x] Released and deployed as 0.7.6, reproducer refused by the installed binary
