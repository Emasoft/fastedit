---
trdd-id: 25ALFPWD
title: Issue 159 move-to-file breaks files that use another function of the source file in Ruby, Lua and C
column: complete
status: archived
created: 2026-12-24T13:17:10+0100
updated: 2026-12-24T18:43:54+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T13:17:10+0100
implementation-commits: [f8ba9f5, be6f878, b238a3c, 69d8b17, a191012, 0278e64, eff55bd, c4cbd19]
---

# Issue 159 move-to-file breaks files that use another function of the source file in Ruby, Lua and C

GitHub issue 159, https://github.com/Emasoft/fastedit/issues/159

## Acceptance checklist
- [x] The examples of the issue run after the move as before, on the command line and through the MCP tool. Go, Lua and C++ are tried too.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.

## STATE — 2026-12-24
- Plan: if nothing is left in the source file, the import is replaced as today. Otherwise a file that does not use the moved function keeps its import, and one that uses it gets the import of the target added below the old one. Where the call names the module (Go, local m = require in Lua), the file is named for manual review. The uses come from tldr, so a failed search must stop these moves too.
- Also to check: _scan_file_named_imports matches only the file name, so an import of another file with the same name in another folder may be changed too.
- Added after a review: only blank lines, comments, header lines, imports and a package line count as nothing left in the source. A file that uses the function but has no import that leads to the source, for example through a third file, is named for manual review. The failed search must then stop these languages too, which reverses a changelog line and a test of issue 158.
- Prototype ready (scratch i159/n3), 42 cases, 36 fail on the code before. Changed after a review: an import that stays in the source counts as something in Ruby, Lua, C and C++, because the importing file gets what it loads.
- Done: merged with pull request 164 as a690365. The examples of the issue were run on main in Ruby, Lua, C and C++. An import of the target that is there already only counts where its place shows that it is enough. Open and tracked apart: issues 161 and 165.

## Approval log

- 2026-12-24T13:17:10+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T14:34:13+0100 — column → dev by main-agent@fastedit. pull request 160 is merged
- 2026-12-24T18:43:54+0100 — COMPLETE by main-agent@fastedit. pull request 164 is merged.
