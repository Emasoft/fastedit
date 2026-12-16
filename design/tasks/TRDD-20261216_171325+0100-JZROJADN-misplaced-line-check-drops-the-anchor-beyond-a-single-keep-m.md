---
trdd-id: JZROJADN
title: Misplaced-line check drops the anchor beyond a single keep-marker
column: dev
status: tasked
created: 2026-12-16T17:13:25+0100
updated: 2026-12-16T17:13:31+0100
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
---

# Misplaced-line check drops the anchor beyond a single keep-marker

GitHub issue 63, reopened. Regression in 0.7.5: with a keep-marker on one side of a new snippet line, the anchor beyond the marker is ignored and a misplaced line is accepted. Follow-up to archived card L115B71P, whose batch path test was also missing.

## Approval log

- 2026-12-16T17:13:25+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Acceptance checklist

- [ ] Regression tests for a marker before and a marker after the new line, and a batch path test
- [ ] Full suite with no failures and real-model tier pass on the release head
- [ ] Released and deployed as 0.7.6, reproducer refused by the installed binary
