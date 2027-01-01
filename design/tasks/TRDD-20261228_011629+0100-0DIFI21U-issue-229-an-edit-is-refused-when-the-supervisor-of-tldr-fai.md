---
trdd-id: 0DIFI21U
title: Issue 229 an edit is refused when the supervisor of tldr fails once
column: todo
status: tasked
created: 2026-12-28T01:16:29+0100
updated: 2026-12-28T01:38:49+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-28T01:16:29+0100
implementation-commits: [ecbd432]
---

# Issue 229 an edit is refused when the supervisor of tldr fails once

GitHub issue Emasoft/fastedit#229, https://github.com/Emasoft/fastedit/issues/229

tldr ended once with exit code 1 and `governor failed to supervise the job: Operation not permitted` on a busy machine (Emasoft/tldr-code#48). fastedit refused the edit.

## Acceptance

- [ ] fastedit asks again, but not without an end.
- [ ] Another failure is not repeated.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-28T01:16:29+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Findings

- 2026-12-28 — ecbd432. Up to three more tries with one second between them. The source of tldr on this Mac waits 5 seconds instead of 0.5 for that case already; it is not in an installed version yet.
