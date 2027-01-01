---
trdd-id: 5O50M9OS
title: A mark that touches a Markdown heading belongs to it (issue 215)
column: testing
status: tasked
created: 2027-01-01T14:37:01+0100
updated: 2027-01-01T14:37:48+0100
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
implementation-commits: [c6307c8]
---

# A mark that touches a Markdown heading belongs to it (issue 215)

## Approval log

- 2027-01-01T14:37:01+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01T14:37:48+0100 — column → testing by main-agent@fastedit.

## Goal

Issue https://github.com/Emasoft/fastedit/issues/215. A comment, a comment written as a link, or an anchor right above a Markdown heading belongs to that heading, in every edit command.

## Design

The forms stand in a table for the language. In Markdown a mark that touches the next heading belongs to it, also without a blank line above it. An end marker has no rule of its own: with one, 35 sections of 576 real files with such marks lost their end marker on a delete.
Left as it is: an opening div above a heading, which can hold several sections, and an end marker that touches the next heading, which goes with that heading when it is deleted. The second was not found in 32,602 real files.

## Checks

- [x] The new tests and the neighbours pass, and the new tests fail on the code before
- [x] On the 576 real files with such marks no section gets longer, and each one that gets shorter loses only marks
- [ ] The full suite passes on the commit that is merged
- [ ] The examples are right on main after the merge, and the issue has a comment
