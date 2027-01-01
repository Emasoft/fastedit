---
trdd-id: 5O50M9OS
title: A mark that touches a Markdown heading belongs to it (issue 215)
column: complete
status: archived
created: 2027-01-01T14:37:01+0100
updated: 2027-01-01T15:11:11+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-01T14:37:01+0100
implementation-commits: [c6307c8, 40e2ea6, 74643ae, fe44f9e]
---

# A mark that touches a Markdown heading belongs to it (issue 215)

## Approval log

- 2027-01-01T14:37:01+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01T14:37:48+0100 — column → testing by main-agent@fastedit.
- 2027-01-01T15:11:11+0100 — Closed by main-agent@fastedit. The GitHub issue stays open until release 0.9.0.
- 2027-01-01T15:11:11+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Goal

Issue https://github.com/Emasoft/fastedit/issues/215. A comment, a comment written as a link, or an anchor right above a Markdown heading belongs to that heading, in every edit command.

## Design

The forms stand in a table for the language. In Markdown a mark that touches the next heading belongs to it, also without a blank line above it. An end marker has no rule of its own: with one, a delete took the end marker of 35 sections in 576 real files with such marks. In 20 of them the start marker stands above the section and was left alone, in 5 it is inside of the section, and in 10 none was found.
Left as it is: an opening div above a heading, which can hold several sections, and an end marker that touches the next heading, which goes with that heading when it is deleted. The second was not found in 32,602 real files.
Also left: when the start marker is inside of the deleted section and a blank line stands above the end marker, the end marker stays alone, as before. An end marker above an anchor or a link definition that touches the heading goes with the heading now. The answer names its line. None of 32,602 real files has such a stack, and a rule for it would have to guess what an end marker is.
A link definition that a link in the file uses is no comment: the review of pull request 238 found that a delete would take it. An end marker right below the text with a blank line under it goes with the section above, as before.
An anchor goes with its heading also when links point to it, as the own anchor of the heading does. 579 real anchors stand above a heading and 272 of them are linked. 221 have a name like their heading, by a rule. The names of the other 51 were read: each marks the heading below it.

## Checks

- [x] The new tests and the neighbours pass, and the new tests fail on the code before
- [x] On the 576 real files with such marks no section gets longer, and each one that gets shorter loses only marks
- [x] The full suite passes on the commit that is merged
- [x] The examples are right on main after the merge, and the issue has a comment
The full suite on 49763e6: 7,002 passed, 0 failed, 44 skipped, 64 deselected. Small checks ran beside it. Pull request 238.
The comparison of the 576 real files and the form check were repeated on the code of 74643ae, with the same result: 574 sections end earlier, each only by marks, and none later.
No used definition stands above a heading in the 576 files, so the rule for those rests on the new tests alone.
The full suite on 15047a2: 7,025 passed, 0 failed, 44 skipped, 64 deselected. Merged with pull request 238 as 1e8536c, which has the same files.
