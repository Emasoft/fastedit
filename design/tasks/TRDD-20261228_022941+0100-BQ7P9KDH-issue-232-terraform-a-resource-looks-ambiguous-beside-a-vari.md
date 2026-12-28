---
trdd-id: BQ7P9KDH
title: Issue 232 Terraform a resource looks ambiguous beside a variable of its name
column: todo
status: tasked
created: 2026-12-28T02:29:41+0100
updated: 2026-12-28T02:29:48+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-28T02:29:41+0100
implementation-commits: [923801a]
---

# Issue 232 Terraform a resource looks ambiguous beside a variable of its name

GitHub issue Emasoft/fastedit#232. Found by the review of pull request 231.

## Acceptance

- [ ] `aws_ami.x` means the resource, also when a variable has the name of its type.
- [ ] The full suite is green and the issue is closed by a pull request.

## Findings

- 2026-12-28 — 923801a: a parent counts only when it stands around the block. The test fails on the code before.

## Approval log

- 2026-12-28T02:29:41+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
