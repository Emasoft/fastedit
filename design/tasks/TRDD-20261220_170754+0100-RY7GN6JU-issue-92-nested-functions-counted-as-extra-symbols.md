---
trdd-id: RY7GN6JU
title: Issue 92 nested functions counted as extra symbols
column: testing
status: tasked
created: 2026-12-20T17:07:54+0100
updated: 2026-12-20T17:37:33+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-20T17:07:54+0100
---

# Issue 92 nested functions counted as extra symbols

## Approval log

- 2026-12-20T17:07:54+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-20T17:37:33+0100 — column → testing by main-agent@fastedit.

## Plan

GitHub issue 92 (Emasoft/fastedit). Symptom 1: the replace guard counted a function declared inside the replaced function as an additional symbol. Fix: _drop_nested_defs in snippet_analysis.py drops a function or method whose line range lies inside another one of the snippet; class members stay. Symptom 2: new lines-edit command, several line ranges in one all-or-nothing edit, parse-checked once. Code on branch fix/issue-92-nested-defs, commit b5cce0a; full suite running before push.
