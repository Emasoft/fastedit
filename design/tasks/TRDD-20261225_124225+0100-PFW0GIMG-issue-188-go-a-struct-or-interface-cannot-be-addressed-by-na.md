---
trdd-id: PFW0GIMG
title: Issue 188 Go a struct or interface cannot be addressed by name
column: dev
status: tasked
created: 2026-12-25T12:42:25+0100
updated: 2026-12-25T15:01:26+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T12:42:25+0100
---

# Issue 188 Go a struct or interface cannot be addressed by name

GitHub issue 188, https://github.com/Emasoft/fastedit/issues/188

The Go entry of the class-like node types is missing, so a type declaration is not in the symbol map. In a file without functions the name comes from tldr, and an edit with a keep-marker then writes a field twice, with exit code 0.

## Acceptance checklist
- [ ] The example of the issue works or is refused with the right reason.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T12:42:25+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T15:01:26+0100 — column → dev by main-agent@fastedit. Code and tests written in a scratch copy
