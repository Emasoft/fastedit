---
trdd-id: HS2WIFK5
title: Issue 98 edit --lines cannot dedent and ignores --indent
column: complete
status: archived
created: 2026-12-22T14:59:04+0100
updated: 2026-12-22T16:53:09+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-22T14:59:04+0100
---

# Issue 98 edit --lines cannot dedent and ignores --indent

## Approval log

- 2026-12-22T14:59:04+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-22T15:12:40+0100 — column → testing by main-agent@fastedit.
- 2026-12-22T16:53:09+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Plan

GitHub issue 98. A column-0 snippet inherits the anchor line's indentation, so no line mode could remove one, and --indent was ignored outside --replace; --replace --indent 0 was ignored too, because the helper took only values above 0. Fix: --indent N places the snippet in --lines, --replace-literal, --insert-after and --insert-before; lines-edit takes an indent key; --indent is refused where it cannot apply (after, delete, merged snippets, JSON value swaps, negative numbers, partial tab levels); the no-change refusal names inherited indentation. Also: writing commands no longer fail after the write when a path cannot be encoded.

## Acceptance checklist

- [x] --indent sets the level in every line mode and in lines-edit, 0 included, and is refused with its reason where it cannot apply (PR 99, merged as 5be9ba2; tests/test_issue98_indent_line_modes.py; full suite 3521 passed, 0 failed; second review found no new issue)
