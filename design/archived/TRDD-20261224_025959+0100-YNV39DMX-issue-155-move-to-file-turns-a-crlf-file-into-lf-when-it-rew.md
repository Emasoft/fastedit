---
trdd-id: YNV39DMX
title: Issue 155 move-to-file turns a CRLF file into LF when it rewrites an import in it
column: complete
status: archived
created: 2026-12-24T02:59:59+0100
updated: 2026-12-24T11:40:49+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T02:59:59+0100
implementation-commits: [9f9c33d]
---

# Issue 155 move-to-file turns a CRLF file into LF when it rewrites an import in it

GitHub issue 155, https://github.com/Emasoft/fastedit/issues/155

## Acceptance checklist
- [x] The examples of the issue give the expected result.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request, or by the one of issue 149 when the cause is the same line.

## Approval log

- 2026-12-24T02:59:59+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T11:01:06+0100 — column → dev by main-agent@fastedit. fixed in pull request 157
- 2026-12-24T11:40:49+0100 — COMPLETE by main-agent@fastedit. merged with pull request 157.

## STATE — 2026-12-24

- Merged with pull request 157, commit 9f9c33d. A rewritten import line keeps its line end, the other lines are not touched.
