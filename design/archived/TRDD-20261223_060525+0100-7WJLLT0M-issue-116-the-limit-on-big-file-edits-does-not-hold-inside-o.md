---
trdd-id: 7WJLLT0M
title: Issue 116 the limit on big-file edits does not hold inside one MCP server
column: complete
status: archived
created: 2026-12-23T06:05:25+0100
updated: 2026-12-27T03:07:05+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T06:05:25+0100
implementation-commits: [cd8b2d1]
---

# Issue 116 the limit on big-file edits does not hold inside one MCP server

GitHub issue 116. heavy_window_or_refusal takes the slot in a pool thread, and slots are reentrant per thread: with a limit of 1, up to 4 edits were inside at once. Take it with reentrant=False. Also check a call that is cancelled while it waits: its thread may take the slot later and nobody releases it.

## Approval log

- 2026-12-23T06:05:25+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27T00:01:50+0100 — column → dev by main-agent@fastedit. Work started
- 2026-12-27 — Result: merged in pull request 203 (e621b4a). 11 of the 12 new tests fail on the code before. Full suite on e2dfaa4 5,810 passed, 0 failed. The MCP tools were tested with a stand-in for the merge.
- 2026-12-27T03:07:05+0100 — COMPLETE by main-agent@fastedit. merged in pull request 203, examples checked on main.

## Acceptance checklist

- [x] No more big-file edits run at once in one server than the limit says, in all three tools.
- [x] A cancelled edit leaves the slot free, with a test that fails on the old code.
- [x] The full suite is green and the issue is closed by a pull request.
