---
trdd-id: FKEIXKAD
title: Issue 255 Rust a struct that has an impl cannot be edited by its name
column: complete
status: archived
created: 2027-01-02T01:42:28+0100
updated: 2027-01-02T03:54:34+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-02T01:42:28+0100
implementation-commits: [6c8629e, 413015b, 8baf85a, 948980b]
---

# Issue 255 Rust a struct that has an impl cannot be edited by its name

## Approval log

- 2027-01-02T01:42:28+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T02:37:23+0100 — column → testing by main-agent@fastedit.
- 2027-01-02T03:54:34+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Goal

Issue https://github.com/Emasoft/fastedit/issues/255. The name of a Rust type means its definition, or another name selects it.

## Checks

- [x] The new tests pass, the full suite passes on the merged commit, and it is on main

## Result

6c8629e: when one definition competes only with an impl or extension of the type, the name means the definition. Delete, move and move-to-file still refuse it, because the impl would stay without its type.
413015b: a planned batch rename refuses the name too, as before; 6c8629e had changed that by mistake. A test holds delete, move, move-to-file and the planned rename.
948980b: the definition wins only when its path is that of every impl or extension. An extension of a type from elsewhere beside an inner type of that name stays ambiguous. Found by the review of pull request 260.
Merged with pull request 260 as 92f9a4e; main has the same files as 230466e, which passed the full suite (7,249 tests).
