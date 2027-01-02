---
trdd-id: YMS9DEC7
title: Issue 245 thousands of open tags or markers are read slowly in Markdown
column: complete
status: archived
created: 2027-01-01T22:51:08+0100
updated: 2027-01-02T01:49:55+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-01T22:51:08+0100
implementation-commits: [8a37610, c28a721]
---

# Issue 245 thousands of open tags or markers are read slowly in Markdown

## Approval log

- 2027-01-01T22:51:08+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T01:49:55+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Goal

Issue https://github.com/Emasoft/fastedit/issues/245. Twice the number of open tags or start comments takes about twice the time.

## Result

8a37610: the cost of an end line is kept and only changed from row to row, and an end comment is compared with the last 100 open starts of its name. Ten shapes with 1,000 and 2,000 open tags take 1.5 to 2.8 times as long for twice the number; the worst takes 0.43 seconds. On ef2a37e the worst took 0.1, on 4b82e7d about 4.
The results are the same as on 4b82e7d: 2,559 random deletes (seeds 4301 to 4303) and all 314,822 sections of the real files.
Limit: with more than 100 open starts of one name above its own, an end comment finds no partner. Then the two are plain comments, as before pull request 243.
Two corrections to the archived card BAO8TTQK. It says that all examples of issue 240 were run and are right on main. The end-marker examples were completed with a start marker, which the issue does not show; its literal text, without a start, still loses the end marker on delete, and the answer names the line. The timing that was open there is this card.
c28a721: a third loop, each opening tag looked through all rows below it. 8,000 div tags with text between took 1.8 seconds on 8a37610, 0.38 here and 0.18 on ef2a37e. Same results again: 2,113 random deletes (seeds 4401 to 4403) and all real files. Cost in instructions on 373 real files with closing tags, counted on 8a37610: 3 percent more than ef2a37e, as on 4b82e7d. The artificial files with 6,500 blocks and with 25,000 lone tags still take 44 and 53 percent more than ef2a37e; that is the limit already named in pull request 243.
Merged with pull request 258 as f6d61d9; main has the same files as 0f63827, which passed the full suite (7,192 tests). One case is left: thousands of start comments inside one summary. It is issue 259.

## Checks

- [x] The new tests pass, and all four fail on 4b82e7d
- [x] The full suite passes on the commit that is merged
- [x] The commit is on main
