---
trdd-id: Q95JV5ZD
title: Issue 103 bracket balance misreads a call that opens a triple-quoted string
column: dev
status: tasked
created: 2026-12-22T20:23:51+0100
updated: 2026-12-25T13:28:47+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-22T20:23:51+0100
---

# Issue 103 bracket balance misreads a call that opens a triple-quoted string

## Plan

GitHub issue 103. _bracket_balance reads quotes line by line, so the closing part of a multi-line string hides a bracket and a balanced edit is declined. Replacing a line above a closing brace with an else-if condition is declined too.

## Acceptance checklist

- [ ] both edits are applied, unbalanced ones are still declined; tests for both; full suite passes

## Approval log

- 2026-12-22T20:23:51+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T13:28:47+0100 — column → dev by main-agent@fastedit. Code written, tests running
