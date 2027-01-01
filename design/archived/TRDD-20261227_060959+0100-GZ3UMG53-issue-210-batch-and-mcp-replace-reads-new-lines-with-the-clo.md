---
trdd-id: GZ3UMG53
title: Issue 210 batch and MCP replace reads new lines with the closing line of the function in different ways
column: complete
status: archived
created: 2026-12-27T06:09:59+0100
updated: 2027-01-01T14:20:04+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T06:09:59+0100
implementation-commits: [c1f4791, d4a5ba5, 8737563, 88d5c0d, c01c7b3, fbfcf0b, 2692095]
---

# Issue 210 batch and MCP replace reads new lines with the closing line of the function in different ways

GitHub issue Emasoft/fastedit#210. Related to TRDD-YZYX9IM2. It has to be decided whether such lines are added or are the whole new body.

## Acceptance

- [x] The table of the issue has one reading, and the lines stand at the level of the function.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T06:09:59+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01 — Merged to main with pull request 236 (41c58e3); the examples were run on that commit. Full suite on 437cbf9, the same files: 6,945 passed, 0 failed. Closed by main-agent@fastedit.
- 2027-01-01T14:20:04+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column todo).

## Findings

- 2027-01-01 — c1f4791. Decision: new lines with the closing line of the function are the whole new body, in all languages, without the model. The tool text says that lines to add come with a marker. Two or more plain lines were added before in most languages. One statement or a comment is still added. Where the old body returns and the new lines do not, the model is asked.
- 2027-01-01 — Real model on the unclear cases in Java: two lines and a guard are put above the old lines, one line is rejected and the file stays. They were put below the return before, and a guard replaced the whole body. Not covered: a JavaScript method in an object, which is no symbol of fastedit, still goes to the model.
- 2027-01-01 — d4a5ba5: an else does not prove that each way returns. Only an if whose branches all end with an exit counts, a switch or a try asks the model. Found by the review of pull request 236.
- 2027-01-01 — 8737563: the check of d4a5ba5 took a Lua elseif without an else and a Swift guard for statements that always return. It lists now what counts, and an unknown shape asks the model. d4a5ba5 was not pushed. Where the last expression is the value of a function, as in Ruby, Elixir and Rust, a plain value at the end counts like a return, as before.
- 2027-01-01 — 88d5c0d: an old body that ends with a plain value, in Ruby or Rust, was still replaced by lines with a return behind a condition. One check now asks whether the new lines return something for sure, for a return and for a value. An old body with a syntax error asks the model too.
- 2027-01-01 — c01c7b3: one value was added below the return or the value of the old body. Now the model is asked. Compilers judged random new bodies for a function that returns a number: all that are replaced without the model compile, 2,304 in Rust and 1,966 in TypeScript. With c1f4791 296 of 1,389 did not in TypeScript. Scripts are not in the repository. Other languages rest on single tests.
- 2027-01-01 — fbfcf0b: Julia and Scala return their last expression too and were not listed. A Scala function with = { was refused as one without a body, also on main. The counts of the compilers: Rust 2,304 of 6,000 bodies replaced, TypeScript 1,966 of 4,000, none wrong. c1f4791: TypeScript 1,389 of 2,000 replaced and 296 wrong, Rust 1,267 of 2,000 replaced and 396 wrong. In Ruby and Elixir one more line below a last call changes the value, as before; the note says that it was added.
- 2027-01-01 — 2692095: only the last statement of the old body was asked whether it returns. With old bodies that return inside of an if, match, switch, try or loop, the commit before replaced 360 of 1,221 wrongly in Rust and 421 of 1,500 in TypeScript. Now 0 of 1,607 and 0 of 1,962. Perl was missing. One more line below a last call is new in Elixir, which asked the model before; the entry above that says as before is wrong for it. Arrow functions in JavaScript ask the model, as before. The refusal of Scala is GitHub issue 237.
