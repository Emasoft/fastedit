---
trdd-id: RS3CBLFK
title: edit --lines refuses or misplaces a multi-line insert (GitHub issue 87)
column: blocked
status: tasked
created: 2026-12-19T04:26:06+0100
updated: 2026-12-19T06:41:21+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-19T04:26:06+0100
review-after: 2027-01-02
pre-block-column: dev
---

# edit --lines refuses or misplaces a multi-line insert (GitHub issue 87)

## Approval log

- 2026-12-19T04:26:06+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-19T05:12:46+0100 — column → blocked by main-agent@fastedit. Not reproduced; waits on reporter data asked on GitHub issue 87

## Findings

- 2026-12-19 Column-0 snippet on an indented anchor tried in two cases (--lines 4:5 and 6:6 on a small TypeScript file): output correct, not reproduced.
- 2026-12-19 The two column-0 cases ran on the installed fastedit 0.8.0+fork, a build from before PR 89.
