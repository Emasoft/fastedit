---
trdd-id: L115B71P
title: Refuse a model merge that misplaces a new snippet line
column: complete
status: archived
created: 2026-12-13T03:02:50+0100
updated: 2026-12-16T14:11:36+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-13T03:02:50+0100
implementation-commits: [452a037, 9aa7318, 7ea89db, 2ece170]
---

# Refuse a model merge that misplaces a new snippet line

GitHub issue 63, reopened. Follow-up to archived card U449CXEP. 0.7.4 refuses a new snippet line placed outside its anchors; an extra copy of a restated line stays undetected (ambiguous).

## Approval log

- 2026-12-13T03:02:50+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-16T14:11:36+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## Acceptance checklist

- [x] Guard refuses a new snippet line outside its anchors (helper, wrapper and batch path tests)
- [x] Full suite and real-model tier pass on the head
- [x] Released and deployed as 0.7.4

## Notes

Supersedes the part of the U449CXEP decision that said a misplaced line is not detected. An extra copy of a restated line stays undetected: a snippet may legitimately repeat a line.
