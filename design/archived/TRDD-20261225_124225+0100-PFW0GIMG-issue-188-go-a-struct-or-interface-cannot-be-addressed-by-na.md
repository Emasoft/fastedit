---
trdd-id: PFW0GIMG
title: Issue 188 Go a struct or interface cannot be addressed by name
column: complete
status: archived
created: 2026-12-25T12:42:25+0100
updated: 2026-12-26T06:28:52+0100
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
implementation-commits: [4e55680, f7c9c4b, 4ef49a0]
---

# Issue 188 Go a struct or interface cannot be addressed by name

GitHub issue 188, https://github.com/Emasoft/fastedit/issues/188

The Go entry of the class-like node types is missing, so a type declaration is not in the symbol map. In a file without functions the name comes from tldr, and an edit with a keep-marker then writes a field twice, with exit code 0.

## Acceptance checklist
- [x] The example of the issue works or is refused with the right reason.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T12:42:25+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T15:01:26+0100 — column → dev by main-agent@fastedit. Code and tests written in a scratch copy
- 2026-12-26 — Result: merged with pull request 195 (3c06c70). delete, --after and an edit with a keep-marker work for the Go struct of the issue; 18 of the 21 new tests fail on 95b7cec.
- 2026-12-26T06:28:52+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 195 (3c06c70); examples checked on main; full suite clean on bd312be.
