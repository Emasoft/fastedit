---
trdd-id: YN7GBS9A
title: Issue 112 one shared merge model for the whole machine
column: todo
status: tasked
created: 2026-12-22T23:37:56+0100
updated: 2026-12-22T23:53:15+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: feature
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-22T23:37:56+0100
---

# Issue 112 one shared merge model for the whole machine

GitHub issue 112. User, 2026-12-22, verbatim: "And have you optimized fastedit to avoid loading multiple instances of the llm model? optimize it as much as you can." Plan: the first edit that needs the model starts one background process on a private local socket; the CLI and all MCP servers use it; requests run one at a time with a time limit, so a hung merge cannot stall the others; it unloads and exits after 5 idle minutes; a newer fastedit or another model replaces it. Fallback when it cannot start, and on Windows: load in the own process with a limit of 1, and an MCP server unloads its engine before it gives up its slot, so an idle server never blocks the others. The pool size no longer adds copies. Tests: unrelated edits from two clients must not affect each other; several CLI commands and MCP servers at once load one copy; measure memory and time before and after.

## Approval log

- 2026-12-22T23:37:56+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## STATE — 2026-12-22

- Stuck request: the shared process has a watchdog. After FASTEDIT_MODEL_REQUEST_TIMEOUT_S (default 300) it answers that client with an error and exits, because a running generation cannot be stopped from inside. Waiting clients see the connection close, start a new process and send their request again. A client tries this at most twice, then reports the error; the file is unchanged.
- Cost of the fallback: an MCP server without the shared process loads the model again for every edit that needs it, because it unloads before it gives up its slot. This is slower than today and only applies when the shared process cannot run.
