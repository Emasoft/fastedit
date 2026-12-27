---
trdd-id: 68UVIJJ7
title: Issue 221 prompt cache copies are kept although reuse is off
column: todo
status: tasked
created: 2026-12-27T13:01:08+0100
updated: 2026-12-27T20:26:49+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T13:01:08+0100
implementation-commits: [fe33fa1]
---

# Issue 221 prompt cache copies are kept although reuse is off

GitHub issue Emasoft/fastedit#221.

The engine copies its prompt cache every 128 tokens. Nothing reads the copies while reuse is off, which is the default, and they stay until the next request.

## Plan

- With reuse off no copy is made. The prompt is still read in steps of 128 tokens, because the cache is quantized after each step.
- With reuse on nothing changes. No code in fastedit turns it on.

## Quality parameters, set before the first result

- No copy in `merge` and `merge_speculative` with reuse off.
- The answers of the real model to the 17 snippets of the tests for issue 201 are the same before and after.
- Peak memory is lower at 512, 1,024 and 2,048 prompt tokens, and it is not slower.

## Measured on 2026-12-27, draft, real model of 1,744 MB, method merge

- Kept after the request: 89, 299 and 1,076 MB before, 0 MB after (504, 996 and 2,040 tokens).
- Peak above the model: 227, 411 and 1,286 MB before, 193, 222 and 367 MB after.
- 51 of 51 answers are the same (17 snippets, three methods). The old code run twice gives the same answers too.
- Speed: not comparable yet, because other programs kept the machine busy.

## Acceptance

- [ ] With reuse off no copy is made in either method.
- [ ] The quality parameters above are met.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T13:01:08+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Findings

- 2026-12-27 — Speed, old and new code in turn in one process, 56 pairs of requests: the new code was faster in 36. The medians of the whole request differ between 5 percent slower and 13 percent faster, on a machine that was busy with other programs.
