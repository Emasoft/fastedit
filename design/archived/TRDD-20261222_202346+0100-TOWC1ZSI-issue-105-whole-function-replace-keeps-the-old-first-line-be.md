---
trdd-id: TOWC1ZSI
title: Issue 105 whole-function replace keeps the old first line beside the new ones
column: complete
status: archived
created: 2026-12-22T20:23:46+0100
updated: 2026-12-22T23:13:08+0100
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
implementation-commits: [5739cf9, 4ed3825, 083254b, fa675de, 9e6285e, 2212448]
---

# Issue 105 whole-function replace keeps the old first line beside the new ones

## Plan

GitHub issue 105, reported by another project. A snippet without a marker restates a whole JavaScript function with two new lines in place of its first body line. The old line stays, exit 0. Issue 34 was the same result with one line and is closed. Find why two new lines escape that check, then replace the function or refuse.

## Acceptance checklist

- [x] the reproducer gives exactly the snippet or a refusal, in the CLI and the MCP tools, with a test for one, two and more new lines; full suite passes

## Approval log

- 2026-12-22T20:23:46+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-22T20:34:07+0100 — column → dev by main-agent@fastedit.
- 2026-12-22T23:13:08+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## STATE — 2026-12-22

- Cause: _leading_restatement_gap needs two restated lines above a change, so a replaced first body line was never judged and stayed beside the new ones.
- Fix (5739cf9): a snippet that writes a function from its signature to its last line, without a marker, goes to the whole-symbol swap. If it leaves out more lines in one place than it adds, it is refused.
- Measured on 467 random whole-function rewrites, old code against new: 401 correct before and after, 41 mixed then correct, 1 mixed then refused, 24 still mixed (Python, last line changed too, issue 107).
- Accepted risk, decided by the main agent: a snippet with as many new lines as it leaves out removes the left-out lines. The success message now names them in the CLI and the MCP tools.
- Found on the way: issue 106 (class loses a method), 107, 108 (PHP goes to the model).
- Later commits: 4ed3825 (note in the success message: how many original lines are not in the snippet, and the first one), 083254b (undo in a batch), fa675de (the note says changed or removed). This replaces the line above that says the message names them.
- Known limit of the note: for a class, a keep-marker followed by a repeated later member is refused. A new field plus a marker alone works. Handled with issue 106.
- Suite on fa675de: 3860 passed in six parts. One 1000-file job test hit its 60-second limit at load 240 and passed on rerun; the job code is the same as on main.
- PR 109. Its review found two cases, fixed after cf821f3: a whole function with --indent was refused, and a function in a wrapping call that closes on a later line was not recognised. The suite runs again before the merge.
- Merged to main with PR 109. Suite on 76468d1: 3871 passed, 0 failed, 41 skipped, 64 deselected. Issue 105 closed. Done.
