---
trdd-id: RS3CBLFK
title: edit --lines refuses or misplaces a multi-line insert (GitHub issue 87)
column: blocked
status: tasked
created: 2026-12-19T04:26:06+0100
updated: 2026-12-22T14:00:13+0100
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
- 2026-12-22 Reproduced on a synthetic 601-line file when the target header is on line 438 and the caller believes it is on 439: --lines 437:438 is refused for parse errors, and 439:439 succeeds with the new test nested inside the existing one. Same results as the report, so an off-by-one range is the likely cause; the reporter's real numbers were never seen, so it is not proven. Unusual line terminators were ruled out on the current test files of the reporting project. Fix a87899a: line edits print the first and last targeted line on success and on refusal.
