---
trdd-id: E4J1C70D
title: Text behind a comment on its line is taken for a comment in Markdown (issue 242)
column: testing
status: tasked
created: 2027-01-01T16:33:12+0100
updated: 2027-01-01T16:57:19+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-01T16:33:12+0100
implementation-commits: [316f483, 1cfcdfd, 276c2b2, 8093b3a]
---

# Text behind a comment on its line is taken for a comment in Markdown (issue 242)

## Approval log

- 2027-01-01T16:33:12+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Goal

Issue https://github.com/Emasoft/fastedit/issues/242. Only a block of comments and anchors alone is a mark of the next Markdown heading.
Made exact in 276c2b2: with text or an image beside the comment the line belongs to the section. A comment with only anchors or other tags beside it stays a mark of the next heading, as before.

## Checks

- [x] The 6 new tests fail on 7723494 and pass now, and in 32,575 real files only the two sections with such text change
- [ ] The full suite passes on the commit that is merged
- [ ] The example is right on main after the merge
2,920 generated lines with comments, tags, anchors and text above a heading: only lines with text differ from main.
The third review of pull request 241 found a tag with > in a quoted value, corrected in 8093b3a. 5,216 generated lines, each with and without a blank line below (the commit message counts them twice): only those with text, an image or an attribute that is no valid HTML differ from main.
