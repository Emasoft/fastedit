---
trdd-id: 90F2JV73
title: Issue 249 Markdown a heading underlined with --- or === is not seen, and delete takes its section
column: dev
status: tasked
created: 2027-01-02T00:35:39+0100
updated: 2027-01-02T13:08:11+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-02T00:35:39+0100
---

# Issue 249 Markdown a heading underlined with --- or === is not seen, and delete takes its section

## Approval log

- 2027-01-02T00:35:39+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T02:37:31+0100 — column → dev by main-agent@fastedit.

## Goal

Issue https://github.com/Emasoft/fastedit/issues/249. What it expects holds, and the results of other edits stay the same.

## Checks

- [ ] The new tests pass, and they fail on the code before
- [ ] The full suite passes on the commit that is merged
- [ ] The commit is on main

## Findings

- 2027-01-02: fix committed as 1275dec. Its first full suite had 1 failure of 7,841: the guard of issue 36 found str.splitlines() in _markdown_heading_depth. For a '#' heading whose text holds one of the eight marks that splitlines ends a line at, --after with a deeper heading went behind the whole section (main and the fixed code put it right below the heading line). Fixed in d018837 (split_lines); tests in d644ae4 (level on nine texts) and 17539ad (through the command, eight marks; all eight fail on the code of 1275dec). The message of d018837 says the returned level is the same; that was not run and is wrong for those headings; it is left as it is. Against main e7d8792 (run with the test file of 1275dec): of 55 tests 34 fail and 21 pass; the 34 are 30 assertions, 3 ValueError (the heading is no symbol: Symbol 'Two' not found) and 1 refusal that does not come (DID NOT RAISE ValueError); counted with scripts_dev/fe92/verify/kinds2.py, one line per failure. Replay through the command on main: the heading is not listed, and delete of the section above leaves an empty file. NEXT: full suite on the last commit, second pull request, merge, then the three boxes.

## ⏵ STATE — READ THIS FIRST ON RESUME (authoritative; supersedes the body) — 2027-01-02

- NEXT ACTION: a clean full suite on the last commit of feat/create-file, then the second pull request (#249, #261 to #265), the bot's review read whole, the merge, and only then the three boxes. Commits so far: 1275dec (fix), d018837 (split_lines), d644ae4 and 17539ad (tests), ca3375e and e14544c (release note of #265). Nothing of them is pushed. Gotcha: /tmp/fe92/scan/ren_old is the main from before pull request 266; main as it is now is e7d8792.
