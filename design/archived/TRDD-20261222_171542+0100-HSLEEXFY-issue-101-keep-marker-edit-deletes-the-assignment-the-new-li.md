---
trdd-id: HSLEEXFY
title: Issue 101 keep-marker edit deletes the assignment the new line reads
column: complete
status: archived
created: 2026-12-22T17:15:42+0100
updated: 2026-12-22T20:34:00+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-22T17:15:42+0100
---

# Issue 101 keep-marker edit deletes the assignment the new line reads

## Plan

GitHub issue 101, found while checking the fork against upstream issue 7. A keep-marker snippet deletes an original line when a new line assigns to the same variable, even when the new line reads that variable (x = clean(x) deletes x = load(a); x += a deletes x = 0). Exit 0, no warning. The rule in deterministic_edit compares only the assignment target and the indentation.

Fix, in text_match.py and in the two places of chunked_merge.py that use the same identity:

- the new line reads its own target and the preserved line does not: keep the preserved line and insert the new one; when the new line sits before the marker, so before the line it needs, refuse
- both read it: the deterministic editor refuses and the message says how to write either edit
- the new line does not read it: replace, as before

Upstream issue 7: its four snippet shapes are correct or refused on the fork. Upstream issue 8: the fork pins mcp below 2 and the installed server imports. Nothing is posted upstream.

## Acceptance checklist

- [x] final rule, simpler than the plan above: a marker edit whose new line names its own variable is refused, with the same message in the CLI and the MCP tools and without asking the model; the merge validator rejects a merge that drops such a line. The message shows how to replace (--lines or the whole definition) and how to add. Call arguments, tag attributes, headers and comments that name the variable are refused too, listed in the changelog. The v0.2.3 replacement tests and the full suite pass (PR 104; full suite 3826 passed, 0 failed; what is left is in issue 102, card TRDD-P9L8KB89)

## Approval log

- 2026-12-22T17:15:42+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-22T20:34:00+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).
