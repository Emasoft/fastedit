---
trdd-id: FSLO3K7G
title: Issue 121 CLI class replace keeps the old method beside the new one
column: complete
status: archived
created: 2026-12-23T10:18:49+0100
updated: 2026-12-23T19:26:20+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T10:18:49+0100
implementation-commits: [40cd3b6, 6469d3f, 79a9c55, 68036bd, 2ace6cc, 9c3b1b5]
---

# Issue 121 CLI class replace keeps the old method beside the new one

GitHub issue 121. On the command line, edit --replace of a class can write a method twice, the old one and the new one, when the snippet lists the members in another order. The text match keeps the lines before its first matching line. Done when such a snippet is written as sent or refused, a snippet with only some members still works as today, with tests in the CLI and a run of all small cases through the CLI route.

## Approval log

- 2026-12-23T10:18:49+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-23T16:35:14+0100 — column → dev by main-agent@fastedit.
- 2026-12-23T19:26:20+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## STATE — 2026-12-23

- Cause confirmed: deterministic_edit returns the duplicate for the example of the issue. It binds the snippet line fb = 1 to line 4 of the class and adds the new method a after it, while the old a before that line stays.
- Rule: for a class snippet without a keep-marker, the text match is discarded when a method or nested type of the file or the snippet is no longer in its class, or when a line is there more often than in either. Members are compared with their definition line, so a setter or an overload is no double. Decorators and labels do not count. After that the class is swapped only when the snippet leaves nothing out, else the edit is refused. In both routes. Prototype on 1872 small Python cases, command line: 17 doubled and 11 with invalid Python before, none after; 13 valid merges are refused now, those looked at had moved a method into another class without a word. Java unchanged.
- Corrects the entry with the rule: after a discarded match the class is swapped under the rule of issue 111, so a field can still go when another line is added in its class; the message names it. Lines are compared per class. In Python, Ruby and JavaScript a method with other parameters counts as a double, elsewhere it can be an overload; PHP classes do not parse on their own and are not covered. On 1162 small Python cases with changed signatures, command line: 9 doubled and 6 invalid before, none after.
- Done: merged with pull request 130 (194159d), last code commit 9c3b1b5. Full suite 4,209 passed, 0 failed. Fields are compared by the name read from the syntax tree. On 1,162 small Python cases, command line: members twice 9 to 0, invalid Python 6 to 0, refused 356 to 376. A keep-marker beside a changed method is issue 127, a method left out while another is added is issue 120.

## Acceptance checklist

- [x] a class snippet is written as sent, merged with each member once and in its class, or refused, in both routes, with tests and a run of the small cases; full suite passes
