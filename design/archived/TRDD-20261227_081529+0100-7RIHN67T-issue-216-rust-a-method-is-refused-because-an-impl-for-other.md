---
trdd-id: 7RIHN67T
title: Issue 216 Rust a method is refused because an impl for other parameters of the type has its name
column: complete
status: archived
created: 2026-12-27T08:15:29+0100
updated: 2027-01-01T13:20:33+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T08:15:29+0100
implementation-commits: [efe58e4, ef8bbd4]
---

# Issue 216 Rust a method is refused because an impl for other parameters of the type has its name

GitHub issue Emasoft/fastedit#216.

## Acceptance

- [x] The edit of the issue is written, and a second method of that name in the same impl is still refused.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T08:15:29+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01 — Merged to main with pull request 234 (80f2e43); the examples were run on that commit. Full suite on ddb983a, the same files: 6,590 passed, 0 failed. Closed by main-agent@fastedit.
- 2027-01-01T13:20:33+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column todo).

## Findings

- 2026-12-27 — 28 pairs of impl blocks were compared with the Rust compiler. Eight valid ones are refused, see the comment on the issue. Differently written types can be the same type (elided lifetime, path, default parameter, alias), so a comparison as text needs guards.
- 2027-01-01 — efe58e4: the headers of the two impl blocks are compared, and only types that differ for certain count as different. 25 of the 28 pairs could be judged by rustc and agree. Random pairs, three runs of 1,500 with the invalid ones taken out: none of 1,148 duplicates is written, 1,553 of 2,773 valid pairs are, the rest is refused as before.
- 2027-01-01 — Gaps: an alias from another file that ignores its parameter, as the type of the impl itself, and a star import that gives Vec, Box, Option or String another meaning. A duplicate method could be written there; the compiler reports it. Some types, such as fn(...) and *const, are not compared and always refused. batch-edit refuses a snippet that brings a second symbol, in Rust and in Python.
- 2027-01-01 — ef8bbd4: a primitive name that the file gives another meaning, as in type u8 = u16, is not certain any more, and neither is a header that the parser cannot read. A duplicate method was written there. Found by the review of pull request 234. The counts for the random pairs did not change, because none of them has such a line.
