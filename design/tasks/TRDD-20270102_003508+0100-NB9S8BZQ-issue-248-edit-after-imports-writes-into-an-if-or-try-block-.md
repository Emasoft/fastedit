---
trdd-id: NB9S8BZQ
title: Issue 248 edit --after-imports writes into an if or try block that holds an import
column: testing
status: tasked
created: 2027-01-02T00:35:08+0100
updated: 2027-01-02T05:33:23+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-02T00:35:08+0100
implementation-commits: [a6a601f]
---

# Issue 248 edit --after-imports writes into an if or try block that holds an import

## Approval log

- 2027-01-02T00:35:08+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T02:37:30+0100 — column → dev by main-agent@fastedit.
- 2027-01-02T05:33:14+0100 — column → testing by main-agent@fastedit.

## Goal

Issue https://github.com/Emasoft/fastedit/issues/248. What it expects holds, and the results of other edits stay the same.

## Checks

- [ ] The new tests pass, and they fail on the code before
- [ ] The full suite passes on the commit that is merged
- [ ] The commit is on main

## Design

To decide with this issue: in Python, JavaScript and TypeScript the block of imports reaches down to the last import above the first definition. With a statement between, as in 'import a', 'start()', 'import b', a new line goes below 'import b', too late for start(). The other languages take the first run since 948980b.
Decided: Python, JavaScript and TypeScript keep their rule, below the last top-level import above the first definition. A file that changes sys.path between two imports needs the new line below the last one, and that is more common than a statement between them that needs the new import. Only imports at the top level count now, which is the fault of this issue.
The reason above was wrong in its number. In 6,000 real Python files with imports, sys.path stands between two imports in 4 and another call in 22. Nearly all of these calls prepare the imports below: requires('gui'), pytest.importorskip, a compat install. So a new import has to stand below them, and the rule stays. In JavaScript and TypeScript the order does not matter, imports are hoisted.
