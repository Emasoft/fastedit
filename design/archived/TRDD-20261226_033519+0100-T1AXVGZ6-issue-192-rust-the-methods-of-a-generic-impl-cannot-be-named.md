---
trdd-id: T1AXVGZ6
title: Issue 192 Rust the methods of a generic impl cannot be named by their type
column: complete
status: archived
created: 2026-12-26T03:35:19+0100
updated: 2026-12-27T17:04:26+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-26T03:35:19+0100
implementation-commits: [426919d]
---

# Issue 192 Rust the methods of a generic impl cannot be named by their type

GitHub issue 192, https://github.com/Emasoft/fastedit/issues/192. The walker takes the name of an impl from a plain type name and finds none for C<T>, so C.a is not found. To decide: naming only the methods keeps --replace C on the struct, a name for the impl itself makes it ambiguous. Done when C.a works for a generic impl and --replace C still replaces the struct, with tests.

## Approval log

- 2026-12-26T03:35:19+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 224 (5f8b9e5). Full suite on bfb164f: 6,324 passed, 0 failed. The examples of the issue were checked on main.
- 2026-12-27T17:04:26+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 224, full suite green, example checked on main.

## Acceptance

- [x] C.a works for a generic impl.
- [x] --replace C still replaces the struct.
- [x] Tests show both, and the issue is closed by a pull request.
