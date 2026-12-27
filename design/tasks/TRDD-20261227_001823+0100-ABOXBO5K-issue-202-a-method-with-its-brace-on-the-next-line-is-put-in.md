---
trdd-id: ABOXBO5K
title: Issue 202 a method with its brace on the next line is put inside the old one
column: dev
status: tasked
created: 2026-12-27T00:18:23+0100
updated: 2026-12-27T06:10:04+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T00:18:23+0100
implementation-commits: [32e5222, 74cbe6f]
---

# Issue 202 a method with its brace on the next line is put inside the old one

GitHub issue 202 on Emasoft/fastedit. Fault, reproducer and expected result are in the issue. It is on main (e28c25d) too, found by random edits with the brace on the next line. The suspected cause, not verified, is that the text match takes the brace line for an anchor.

## Approval log

- 2026-12-27T00:18:23+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Acceptance checklist

- [ ] The example of the issue goes to the model or is refused, and no new body with a bare block is put above the old one.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.
