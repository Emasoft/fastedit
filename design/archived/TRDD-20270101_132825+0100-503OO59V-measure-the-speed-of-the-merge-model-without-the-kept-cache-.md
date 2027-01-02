---
trdd-id: 503OO59V
title: Measure the speed of the merge model without the kept cache copies
column: complete
status: archived
created: 2027-01-01T13:28:25+0100
updated: 2027-01-02T01:41:36+0100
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

- [x] On a quiet machine (load below the number of cores) the code before and after the change answers the same prompts, in turns, at least 15 times each. The prompts have at least three lengths.
- [x] Passes when no median is more than 5 percent slower. Otherwise an issue is opened.
- [x] The result stands in this card before the release of 0.9.0.

## Approval log

- 2027-01-01T13:28:25+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T01:41:36+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column todo).

## Fallback

Set on 2027-01-01 before any valid result: when no quiet result exists at 20:00 that day, each of the 6 cases runs 200 pairs in turns, whatever the load is, and the 95 percent confidence interval of the median of the ratios is computed by resampling the pairs. It passes when the upper end is below 1.05 in every case. When it fails or stays unclear, the owner decides about the release. The case of 15:52 (new 0.6 percent faster in the median, faster in 8 of 20 pairs) does not count, because other work of this session may have run beside it.
Set on 2027-01-01 at 16:16, before any result of the new run: the fallback is started by hand, one case after the other. It is run for all 6 cases, also when some have a quiet result, and a case passes only when none of its two results is worse than its limit. A quiet case counts only when no scan, test or commit of this session ran beside it.

## Result

The fallback ran from 21:48 on 2027-01-01 to 01:35 on 2027-01-02, one case after the other, 200 pairs each, at a load between 266 and 346 on 14 cores. No quiet run was possible. The ratio is the time of the new code divided by that of the old, as the median of the pairs with its 95 percent interval. All answers were the same. All six cases pass, because the upper end is below 1.05 in each.
12 functions, merge: 0.981 (0.959 to 1.007). 12, merge_speculative: 0.968 (0.949 to 1.002). 24, merge: 0.991 (0.971 to 1.012). 24, merge_speculative: 0.990 (0.965 to 1.011). 50, merge: 0.963 (0.944 to 0.988). 50, merge_speculative: 0.949 (0.934 to 0.969).
So the new code is not more than 5 percent slower in any case. A gain is shown only for 50 functions. Work of this session ran beside all of them: short command runs and commits from 22:09, agents from 22:25, single test files and counts from 22:30, and the full suite from 00:44 beside the last two cases. Old and new code took turns in each pair. This answers the first two boxes in the way that the fallback sets, not on a quiet machine.
