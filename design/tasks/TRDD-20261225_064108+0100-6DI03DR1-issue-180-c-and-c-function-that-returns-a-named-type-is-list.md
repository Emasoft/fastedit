---
trdd-id: 6DI03DR1
title: Issue 180 C and C++ function that returns a named type is listed under the name of that type
column: todo
status: tasked
created: 2026-12-25T06:41:08+0100
updated: 2026-12-25T06:41:08+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T06:41:08+0100
---

# Issue 180 C and C++ function that returns a named type is listed under the name of that type

GitHub issue 180, https://github.com/Emasoft/fastedit/issues/180

Foo make(void) is listed as Foo in C and C++: edit and delete do not find make, and delete Foo deletes the function. The name has to come from the declarator of the function.

## Acceptance checklist
- [ ] Functions that return a named type, a pointer or reference to one, methods, operators, destructors and template functions have their own name in the symbol map.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T06:41:08+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
