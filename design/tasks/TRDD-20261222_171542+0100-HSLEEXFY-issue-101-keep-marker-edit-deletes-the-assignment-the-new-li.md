---
trdd-id: HSLEEXFY
title: Issue 101 keep-marker edit deletes the assignment the new line reads
column: testing
status: tasked
created: 2026-12-22T17:15:42+0100
updated: 2026-12-22T17:39:53+0100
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

- [ ] final rule, simpler than the plan above: a marker edit whose new line names its own variable is refused on the command line, and on the MCP path a merge that drops the old line is rejected. The refusal shows how to add or replace, and both ways are tested. Call arguments, tag attributes and comments that name the variable are refused too, listed in the changelog. Condition and loop headers still replace by design. The v0.2.3 replacement tests and the full suite pass

## Approval log

- 2026-12-22T17:15:42+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
