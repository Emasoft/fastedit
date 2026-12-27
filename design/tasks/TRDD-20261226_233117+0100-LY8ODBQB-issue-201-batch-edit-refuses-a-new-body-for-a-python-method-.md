---
trdd-id: LY8ODBQB
title: Issue 201 batch-edit refuses a new body for a Python method or a Kotlin function with a block
column: dev
status: tasked
created: 2026-12-26T23:31:17+0100
updated: 2026-12-27T04:01:47+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-26T23:31:17+0100
---

# Issue 201 batch-edit refuses a new body for a Python method or a Kotlin function with a block

GitHub issue 201, https://github.com/Emasoft/fastedit/issues/201

The library puts the old signature above a new body. In a Python class it leaves the body at the level of the signature, and in Kotlin it loses the braces of the function. The syntax check refuses to write, so the file stays as it was.

## Acceptance checklist
- [ ] Both examples of the issue are written.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-26T23:31:17+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Findings

- 2026-12-27 — The Kotlin example was run with the real model: the block is put above the old body and written. The first box is ticked for that reading. A whole new Kotlin body is refused after the answer of the model; that is part of TRDD-YZYX9IM2.
