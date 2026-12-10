---
trdd-id: D8N2NBRZ
title: Chunked merge never writes a snippet line onto unrelated lines and batch-edit refuses unknown keys (issue 63)
column: todo
status: tasked
created: 2026-12-09T06:05:56+0100
updated: 2026-12-09T06:05:56+0100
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
---

# Chunked merge never writes a snippet line onto unrelated lines and batch-edit refuses unknown keys (issue 63)

## Problem
GitHub issue 63. Two defects, both reproduced 2026-12-09 on candidate b37e0c8 with the reporter's 362-line .mjs file (copies only, under reports_dev/issue63/).
1. `batch-edit` silently drops unknown entry keys such as `"lines": "A:B"`: CLI `cli.py` `_cmd_batch_edit_locked` reads only snippet/after/replace; MCP `mcp/tools_edit.py` `fast_batch_edit` reads those plus preserve_siblings. Each entry becomes an untargeted snippet edit.
2. The untargeted chunked merge applies one snippet in several chunks. Batch of 7 one-line timeout bumps: exit 0, 'Applied 7 edits', 2 targets got another edit's new line and 5 unrelated lines were overwritten with copies of snippet lines (run-20261209_055247-candidate.log). A single `edit --snippet <one line>`: exit 0, 'Applied edit ... 3 chunk(s)', the line written at 144 (right) plus 243 and 357 (single-20261209_060345/). Per-chunk trait checks pass because each chunk is locally faithful; only a whole-file view sees the duplication. Sequential `edit --lines` gives the exact expected file. Undo works (one backup per batch).

## Acceptance
1. Both batch entry points share one parser that rejects any key outside the BatchEdit fields, naming entry index and key, before anything is read; `lines` gets a pointer to `fastedit edit --lines FROM:TO` (lines support inside batch is out of scope).
2. After every chunked merge (single and batch), the whole merged file is checked: no stripped non-blank line containing a letter or digit may occur more often than in the original plus all snippets. A violation raises the existing ValueError refusal; exit 1; file unchanged; message names the line and suggests --lines or --replace-literal.
3. Regression tests for both, sized like neighbours, plus the reproduction rerun showing refusal instead of corruption.

## Approval log

- 2026-12-09T06:05:56+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
