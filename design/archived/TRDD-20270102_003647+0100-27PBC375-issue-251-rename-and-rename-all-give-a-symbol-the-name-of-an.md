---
trdd-id: 27PBC375
title: Issue 251 rename and rename-all give a symbol the name of another one without a word
column: complete
status: archived
created: 2027-01-02T00:36:47+0100
updated: 2027-01-02T12:04:15+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-02T00:36:47+0100
implementation-commits: [a6a601f, d2849eb, 9050c52, 1153e8a, 5d69797, fb53457, f759d1a, 3ac12b0, 0fd14d9, b51279d, 7d75eb1, e7d8792]
---

# Issue 251 rename and rename-all give a symbol the name of another one without a word

## Approval log

- 2027-01-02T00:36:47+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T02:37:35+0100 — column → dev by main-agent@fastedit.
- 2027-01-02T05:33:17+0100 — column → testing by main-agent@fastedit.
- 2027-01-02T12:04:15+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Goal

Issue https://github.com/Emasoft/fastedit/issues/251. What it expects holds, and the results of other edits stay the same.

## Checks

- [x] The new tests pass, and they fail on the code before
- [x] The full suite passes on the commit that is merged
- [x] The commit is on main

## Result

a6a601f. Measured with the single-file engine: 1,877 renames of real symbols in 17 languages to a new name, 1,872 give the same file as before, 4 are refused rightly and 1 needlessly (a C++ header read as C). 1,058 renames to a name used elsewhere in the file: 271 refused, 45 of them read, all defensible. Not measured: rename-all, the MCP tools, the notes, files over 60,000 characters. Not seen: names in other files of a Go or Java package, inherited members, wildcard imports, and by reading the rule the Bash commands 'printf -v' and 'getopts'.

## Execution checks

- 2027-01-02: merged with pull request 266 (merge commit e7d8792, head 7d75eb1, tree of main equal to the tested commit). Full suite on 7d75eb1: 7651 passed, 0 failed. Fourth bot review 5/5 without a finding. Issue replay through the command on 7d75eb1 does what the issue expects. Run-and-compare on 7d75eb1 (random Python and JavaScript programs, 80 compiler programs): summary identical to the run before; the distinct programs were not counted again. Known: a name only read in a parameter default is judged inside the function (needless refusal, to-do entry 77).
