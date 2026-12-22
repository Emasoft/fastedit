---
trdd-id: TOWC1ZSI
title: Issue 105 whole-function replace keeps the old first line beside the new ones
column: dev
status: tasked
created: 2026-12-22T20:23:46+0100
updated: 2026-12-22T20:34:07+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-22T20:23:46+0100
---

# Issue 105 whole-function replace keeps the old first line beside the new ones

## Plan

GitHub issue 105, reported by another project. A snippet without a marker restates a whole JavaScript function with two new lines in place of its first body line. The old line stays, exit 0. Issue 34 was the same result with one line and is closed. Find why two new lines escape that check, then replace the function or refuse.

## Acceptance checklist

- [ ] the reproducer gives exactly the snippet or a refusal, in the CLI and the MCP tools, with a test for one, two and more new lines; full suite passes

## Approval log

- 2026-12-22T20:23:46+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-22T20:34:07+0100 — column → dev by main-agent@fastedit.
