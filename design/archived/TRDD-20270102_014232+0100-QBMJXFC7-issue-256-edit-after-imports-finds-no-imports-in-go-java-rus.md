---
trdd-id: QBMJXFC7
title: Issue 256 edit after-imports finds no imports in Go, Java, Rust, Ruby and others
column: complete
status: archived
created: 2027-01-02T01:42:32+0100
updated: 2027-01-02T03:54:35+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-02T01:42:32+0100
implementation-commits: [6c8629e, 413015b, 8baf85a, 948980b]
---

# Issue 256 edit after-imports finds no imports in Go, Java, Rust, Ruby and others

## Approval log

- 2027-01-02T01:42:32+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T02:37:25+0100 — column → testing by main-agent@fastedit.
- 2027-01-02T03:54:35+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Goal

Issue https://github.com/Emasoft/fastedit/issues/256. The new line goes below the imports in each language that has them, or the message and the help name the languages.

## Checks

- [x] The new tests pass, the full suite passes on the merged commit, and it is on main

## Result

6c8629e: 14 more languages, looked up only when an edit names the imports, so the symbol map is the same as before. New lines go below the first run of imports at the top level. Not found: imports inside of the include guard of a C header and inside of a PHP namespace with braces; the edit is refused then. Dart, R, Solidity, Objective-C and SCSS were in the first draft and are out, because fastedit does not know their files.
948980b: the run of imports ends at the first statement that is no import and no comment, no longer at the next definition. Found by the review of pull request 260.
Merged with pull request 260 as 92f9a4e; main has the same files as 230466e, which passed the full suite (7,249 tests).
