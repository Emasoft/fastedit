---
trdd-id: XUZEB197
title: Issue 111 MCP tools refuse a complete class in replace
column: todo
status: tasked
created: 2026-12-22T23:38:01+0100
updated: 2026-12-23T02:04:55+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-22T23:38:01+0100
---

# Issue 111 MCP tools refuse a complete class in replace

GitHub issue 111. Use the lost-method comparison of issue 106 instead of refusing every class snippet that holds a method. Done when the MCP tools write the same complete class as the CLI, with tests.

## Approval log

- 2026-12-22T23:38:01+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-23T01:47:05+0100 — column → dev by main-agent@fastedit.
- 2026-12-23T02:04:55+0100 — column → todo by main-agent@fastedit.

## Acceptance checklist

- [ ] the MCP tools write the same complete class as the CLI, with tests; full suite passes

## STATE — 2026-12-23

- The library writes a class snippet with methods when no more methods are missing than new. Only the model path still refuses it, and a snippet with methods beside a keep-marker. This replaces decision 51, made by the main agent in TRDD-DNPINT3Q.
- 462 random class edits in four languages: CLI and library give the same result for 461; one Java edit is refused by the CLI and goes to the model in the library. For a class the success message names a single missing line, because it can be a field.
- Taken out of the branch again (245b883, reverted in c6e6f9c). Open before it returns: a nested class the snippet leaves out must count as lost; one method dropped and another added is written, which the MCP tools refused before; it needs a proposal, because it reverses decision 51. 437 of the 462 edits are distinct.
