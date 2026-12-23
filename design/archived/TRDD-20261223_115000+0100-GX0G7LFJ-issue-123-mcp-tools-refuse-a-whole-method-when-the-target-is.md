---
trdd-id: GX0G7LFJ
title: Issue 123 MCP tools refuse a whole method when the target is qualified
column: complete
status: archived
created: 2026-12-23T11:50:00+0100
updated: 2026-12-23T15:44:27+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T11:50:00+0100
implementation-commits: [89aba20, edfb9f2]
---

# Issue 123 MCP tools refuse a whole method when the target is qualified

GitHub issue 123. The library refuses replace='K.go' with a snippet that restates the method, in Python, Java and Ruby, and sends it to the model in TypeScript; replace='go' is written. The refusals for class snippets recommend the qualified form. Done when a qualified target accepts what the bare name accepts, in the library, the MCP tools and batch edits, also when two classes share the method name, with tests.

## Approval log

- 2026-12-23T11:50:00+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-23T14:36:02+0100 — column → dev by main-agent@fastedit.
- 2026-12-23T15:44:27+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## STATE — 2026-12-23

- Rule: the last part of a qualified target counts as its own name when it is the outermost definition of the snippet, or when the parser finds none, as for a TypeScript method alone. After the target is found, its own name in the symbol map is compared, so a TOML table or an Elixir module with a dot in the name is not taken for its last part. Also fixes the Elixir limit of pull request 122.
- Merged on main with pull request 125, commits 89aba20 and edfb9f2. Full suite 4113 passed, 0 failed.

## Acceptance checklist

- [x] a qualified target accepts what the bare name accepts, in the library, the MCP tools and batch edits, also when two classes share the method name, with tests
