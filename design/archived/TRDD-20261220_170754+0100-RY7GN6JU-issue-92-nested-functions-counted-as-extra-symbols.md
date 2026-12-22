---
trdd-id: RY7GN6JU
title: Issue 92 nested functions counted as extra symbols
column: complete
status: archived
created: 2026-12-20T17:07:54+0100
updated: 2026-12-22T13:27:21+0100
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
- 2026-12-22T13:27:21+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Plan

GitHub issue 92 (Emasoft/fastedit). Symptom 1: the replace guard counted a function declared inside the replaced function as an additional symbol. Fix: _drop_nested_defs in snippet_analysis.py drops a function or method whose line range lies inside another one of the snippet; class members stay. Symptom 2: new lines-edit command, several line ranges in one all-or-nothing edit, parse-checked once. Code on branch fix/issue-92-nested-defs, commit b5cce0a; full suite running before push.
Status 2026-12-20: full suite 3471 passed, exit 0. Old guard returns ['inner'] for the JS and Python nested snippet, the fixed one returns []. PR 93 open (not merged): the owner may veto or rename lines-edit first. Changelog Unreleased lists only 92; entries for 85, 88, 89, 91 are missing. UBS ran on 3 of 8 files.
Update 2026-12-20: symptom 1 split into PR 94 and merged to main as 10d4721. Basis: owner orders decide yourself and do not wait for approvals; Greptile never re-reviewed the final head and its outdated thread was resolved by the agent. Full suite clean (3462 passed) at d2a2934; the last commit 4ec9596 adds one test, run alone. Known limit: a nested function on its container first or last line stays refused. The batch scale timeout seen once is unexplained. PR 93 (lines-edit) stays open for the owner; its branch now merges main (4dc051d, unpushed) and its full suite is running.
Update 2026-12-22: the owner ordered 'merge all into main'. PR 93 (lines-edit, symptom 2) merged to main as 319df98. Evidence at its head 4dc051d: full suite 3475 passed, 0 failed (the earlier resource-hub failure did not recur); UBS on the three changed source files 0 critical and 0 warnings; ruff clean; both SKILL.md copies identical. Known limit unchanged: a nested function on the first or last line of its container is still refused. Not tried on the reporter's 400-line file. Installation on the owner's Mac is separate and still pending.

## Acceptance checklist

- [x] A function nested inside the replaced function is not an additional symbol (PR 94, merged as 10d4721; tests/test_issue92_nested_defs.py)
- [x] Several line ranges change in one all-or-nothing, parse-checked edit (PR 93, merged as 319df98; tests/test_issue92_lines_edit.py; full suite 3475 passed)
