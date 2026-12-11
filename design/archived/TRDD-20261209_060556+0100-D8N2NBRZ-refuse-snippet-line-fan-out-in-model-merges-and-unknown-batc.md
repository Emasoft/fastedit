---
trdd-id: D8N2NBRZ
title: Refuse snippet-line fan-out in model merges and unknown batch-edit keys (issue 63)
column: complete
status: archived
created: 2026-12-09T06:05:56+0100
updated: 2026-12-11T07:45:50+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-09T06:05:56+0100
implementation-commits: [146af94, 07a4483, 171ebd1]
---

# Refuse snippet-line fan-out in model merges and unknown batch-edit keys (issue 63)

## Problem
GitHub issue 63. Two defects, both reproduced 2026-12-09 on candidate b37e0c8 with the reporter's 362-line .mjs file (copies only, under reports_dev/issue63/).
1. `batch-edit` silently drops unknown entry keys such as `"lines": "A:B"`: CLI `cli.py` `_cmd_batch_edit_locked` reads only snippet/after/replace; MCP `mcp/tools_edit.py` `fast_batch_edit` reads those plus preserve_siblings. Each entry becomes an untargeted snippet edit.
2. The untargeted chunked merge applies one snippet in several chunks. Batch of 7 one-line timeout bumps: exit 0, 'Applied 7 edits', 2 targets got another edit's new line and 5 unrelated lines were overwritten with copies of snippet lines (run-20261209_055247-candidate.log). A single `edit --snippet <one line>`: exit 0, 'Applied edit ... 3 chunk(s)', the line written at 144 (right) plus 243 and 357 (single-20261209_060345/). Per-chunk trait checks pass because each chunk is locally faithful; only a whole-file view sees the duplication. Sequential `edit --lines` gives the exact expected file. Undo works (one backup per batch).

## Acceptance
1. Both batch entry points share one parser that rejects any key outside the BatchEdit fields, naming entry index and key, before anything is read; `lines` gets a pointer to `fastedit edit --lines FROM:TO` (lines support inside batch is out of scope).
2. Every merge that used the model (single and batch) is checked for fan-out. For each snippet line holding a letter or digit, the merge may add at most as many copies as the snippet holds. A violation raises ValueError: exit 1, file unchanged, message names the line and suggests --lines or --replace-literal. Not covered (issue 63 stays open for it): one misplaced line, or one extra copy of a line the snippet restates.
3. Regression tests for both, sized like neighbours, plus the reproduction rerun showing refusal instead of corruption.

## Approval log

- 2026-12-09T06:05:56+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-10T11:16:24+0100 — column → dev by main-agent@fastedit.
- 2026-12-11T07:45:50+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## Decisions

2026-12-10: refuse after the model merge (the guard catches fan-out only, not a single misplaced line). Worker spec (scratch): reports_dev/issue63/spec-D8N2NBRZ.md

## STATE

2026-12-11: shipped in 0.7.0, merge a25a3fc (PR 66). Full suite 3352 passed, real-model tier 28 passed on 34e591f. Real-model rerun of the reproduction refused with the file unchanged. Issue 63 stays open for the uncovered cases.

## Acceptance checklist done

- [x] Unknown batch keys are refused at both batch entry points, naming entry index and key
- [x] A model merge that fans out a snippet line is refused with the file unchanged
- [x] Regression tests added and the reproduction rerun shows a refusal
