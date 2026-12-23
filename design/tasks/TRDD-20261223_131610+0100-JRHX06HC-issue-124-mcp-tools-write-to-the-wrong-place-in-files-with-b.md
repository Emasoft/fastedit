---
trdd-id: JRHX06HC
title: Issue 124 MCP tools write to the wrong place in files with bare CR line ends
column: todo
status: tasked
created: 2026-12-23T13:16:10+0100
updated: 2026-12-23T13:16:10+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T13:16:10+0100
---

# Issue 124 MCP tools write to the wrong place in files with bare CR line ends

GitHub issue 124. The parser does not take a bare CR for a line end. The replace route is fixed with issue 111; after, a snippet with bare CR line ends and other callers of get_ast_map_from_source are open. Done when no route of the library writes to a wrong line in such a file, best in get_ast_map_from_source itself, with tests for replace, after and batch edits.

## Approval log

- 2026-12-23T13:16:10+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
