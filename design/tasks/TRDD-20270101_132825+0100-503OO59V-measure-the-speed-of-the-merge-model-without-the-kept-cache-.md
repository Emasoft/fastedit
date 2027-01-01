---
trdd-id: 503OO59V
title: Measure the speed of the merge model without the kept cache copies
column: todo
status: tasked
created: 2027-01-01T13:28:25+0100
updated: 2027-01-01T16:16:27+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: audit
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-01T13:28:25+0100
---

# Measure the speed of the merge model without the kept cache copies

Follow-up of TRDD-68UVIJJ7 (GitHub issue 221). That card says "it is not slower". The measurement behind it was made on a busy machine: 36 of 56 pairs were faster, and 2 of 6 medians were 5 percent slower. So that was not shown.

## Acceptance

- [ ] On a quiet machine (load below the number of cores) the code before and after the change answers the same prompts, in turns, at least 15 times each. The prompts have at least three lengths.
- [ ] Passes when no median is more than 5 percent slower. Otherwise an issue is opened.
- [ ] The result stands in this card before the release of 0.9.0.

## Approval log

- 2027-01-01T13:28:25+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Fallback

Set on 2027-01-01 before any valid result: when no quiet result exists at 20:00 that day, each of the 6 cases runs 200 pairs in turns, whatever the load is, and the 95 percent confidence interval of the median of the ratios is computed by resampling the pairs. It passes when the upper end is below 1.05 in every case. When it fails or stays unclear, the owner decides about the release. The case of 15:52 (new 0.6 percent faster in the median, faster in 8 of 20 pairs) does not count, because other work of this session may have run beside it.
Set on 2027-01-01 at 16:16, before any result of the new run: the fallback is started by hand, one case after the other. It is run for all 6 cases, also when some have a quiet result, and a case passes only when none of its two results is worse than its limit. A quiet case counts only when no scan, test or commit of this session ran beside it.
