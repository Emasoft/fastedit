---
trdd-id: 4TCYX6X0
title: Issue 265 move-to-file does not read the imports of mjs, cjs, mts, cts, pyi and pyw files
column: todo
status: tasked
created: 2027-01-02T05:43:11+0100
updated: 2027-01-02T13:02:15+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-02T05:43:11+0100
---

# Issue 265 move-to-file does not read the imports of mjs, cjs, mts, cts, pyi and pyw files

## Approval log

- 2027-01-02T05:43:11+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Goal

Issue https://github.com/Emasoft/fastedit/issues/265. These files are searched like .js, .ts and .py files.

## Checks

- [ ] The new tests pass, the full suite passes on the merged commit, and it is on main

## Findings

- 2027-01-02, correction: on main e7d8792 a named import in an .mjs, .cjs, .pyi or .pyw file is rewritten already (the lost .js ending of .mjs and .cjs was a fault of 92f9a4e, gone with pull request 266). What fails on e7d8792, by the new tests: an import in an .mts or .cts file keeps the old path (2 assertions); a move from or to an .mts, .cts or .mjs file is refused as an unsupported ending (6 ValueError); export * in .mts and .cjs and from a import * in .pyi and .pyw are not named for review (4 assertions); rename and the search for callers do not see .mts and .cts (2 assertions). 8 of the 22 tests pass on main unchanged. The message of 1275dec and the title of the issue say more than that; the release note and the docstring of the test file were corrected.
