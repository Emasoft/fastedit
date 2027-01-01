---
trdd-id: QIVESIPU
title: A comment as a link is not seen when a link has the same text (issue 239)
column: complete
status: archived
created: 2027-01-01T15:13:37+0100
updated: 2027-01-01T17:05:22+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-01T15:13:37+0100
implementation-commits: [8b27986, a21b6f8, 1cfcdfd, 276c2b2]
---

# A comment as a link is not seen when a link has the same text (issue 239)

## Approval log

- 2027-01-01T15:13:37+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01T15:15:56+0100 — column → testing by main-agent@fastedit.
- 2027-01-01T17:05:22+0100 — Closed by main-agent@fastedit.
- 2027-01-01T17:05:22+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Goal

Issue https://github.com/Emasoft/fastedit/issues/239. A comment written as a link is seen as one, also when an ordinary link in the file has the same text.

## Checks

- [x] The new tests pass and fail on main (1e8536c)
- [x] The full suite passes on the commit that is merged
- [x] The example of the issue is right on main after the merge
markdown-it as the judge, 14,280 generated texts with links and a definition above a heading: no used definition is lost that main keeps. Lost on both: 2, with a line like [a]: y inside of a paragraph. Comments kept for no reason: 3,069 on main, 2,463 in 1cfcdfd.
With 276c2b2 1,540 comments are missed: 452 with the label only in a code sample, 368 with an address of an unusual form such as (<x y>), 228 mixed with code, 214 right behind a ], 198 only behind a backslash, 80 others, each of those read with an escaped bracket.
The full suite on 9586263: 7,071 passed, 0 failed, 44 skipped, 64 deselected. Merged with pull request 241 as ef2a37e, which has the same files. The fourth review had no finding. Beside a comment, &nbsp; counts as text on purpose: it is no tag, and the line belongs to the section above, which is not so before.
