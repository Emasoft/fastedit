---
trdd-id: BQ7P9KDH
title: Issue 232 Terraform a resource looks ambiguous beside a variable of its name
column: complete
status: archived
created: 2026-12-28T02:29:41+0100
updated: 2027-01-01T12:44:29+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-28T02:29:41+0100
implementation-commits: [923801a, 9661859]
---

# Issue 232 Terraform a resource looks ambiguous beside a variable of its name

GitHub issue Emasoft/fastedit#232. Found by the review of pull request 231.

## Acceptance

- [x] `aws_ami.x` means the resource, also when a variable has the name of its type.
- [x] The full suite is green and the issue is closed by a pull request.

## Findings

- 2026-12-28 — 923801a: a parent counts only when it stands around the block. The test fails on the code before.
- 2026-12-28 — Replaces the entry about 923801a: that rule changed the lookup in all languages, and in a Rust file with impl C and impl C<u16> the name C.a found one of two methods. 9661859 limits it to a parent that is a label, as in Terraform. The review found it; no version with it was pushed.
- 2026-12-28 — main does not have this fault, because it has no grammar for Terraform. It came with issue 198.

## Approval log

- 2026-12-28T02:29:41+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01 — Merged to main with pull request 231 (efde349); the examples were run on that commit. Full suite on 1a744e6, the same files: 6,515 passed, 0 failed. Closed by main-agent@fastedit.
- 2027-01-01T12:44:29+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column todo).
