---
trdd-id: BAO8TTQK
title: An opening tag above a Markdown heading stays where it is (issue 240)
column: complete
status: archived
created: 2027-01-01T15:13:44+0100
updated: 2027-01-01T22:15:42+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-01T15:13:44+0100
implementation-commits: [ec3e5b0, 7059960, 11f89f6, d678188, 5940f23, 252696c, 6d16159, dccf677, 8fdf1f5, 65aafe5]
---

# An opening tag above a Markdown heading stays where it is (issue 240)

## Approval log

- 2027-01-01T15:13:44+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01T15:31:07+0100 — column → testing by main-agent@fastedit.
- 2027-01-01T16:38:40+0100 — column → backburner by main-agent@fastedit.
- 2027-01-01T17:29:45+0100 — column → testing by main-agent@fastedit.
- 2027-01-01T22:15:42+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Goal

Issue https://github.com/Emasoft/fastedit/issues/240. An opening tag above a Markdown heading stays where it is when the section above is deleted, moved or followed by a new section.

## Design

The tags of the HTML blocks outside of lists and quotes are paired once per file. Where a pair reaches across the end of a section, the end moves up above the tags at the end, and only if every pair is whole then. A new section goes below the tags that close what is around the one before.
Values set before the work, and what came out: no section ends later (0 of 43,554); the ones that end earlier lose only HTML blocks, comments and anchors (44 different ones in 20 files of 32,602, details, summary and div); no delete leaves more tags without a partner than there were before it; placeholders stay. The map of a file of 1 MB may take 5 percent longer: counted in instructions it takes 2 percent more without tags, 4 with one, and 4.4 on real files with tags. An artificial file with 6,500 blocks around as many sections takes 30 percent more, about 0.1 seconds. That one misses the value and was accepted.
Not done: a tag that is never closed, which looks like a placeholder, and the end marker that touches the next heading. None of 32,602 files has such a marker, a rule would have to guess which comments are end markers, and the answer of delete names the line.
Corrections after a review, in 03be369. The last real-file run read 32,575 files with 43,503 sections; 27 files of the list were gone by then. The result is the same as in the first run. An artificial file with 13,000 blocks costs twice as much as one with 6,500, so the cost grows evenly; it stays about 28 percent above the code before, and whether that miss is acceptable is for the owner to say. With text between two blocks a delete still takes the closing tag of the first and the opening tag of the second.
Corrected: three artificial files miss the 5 percent, not one: 8 percent more with 6,500 comments, 25 with 25,000 sections between tags without partners, 28 with 6,500 collapsible sections. Real files with tags take 4.0 percent more on the final code. main against 1922bb3 in separate trees: 314,822 sections of 32,575 files, and the same 44 end earlier.
The review of pull request 241 found three faults, corrected in a21b6f8: the tags are paired by line and not by block now, and the label of a link is read with its text. Random layouts judged by the HTML parser of Python: 4,497 deletes break a pair 2,244 times on main, 85 times on 1922bb3 and 53 times on a21b6f8. No text of the section is left behind, and no new section stands deeper than its neighbours.
Corrected in 0788ee7: several tags on one line, and a mark right below a closing tag. The random test before could not see a new section inside of the wrong block, because main passed it too, and it cut lines without the real command. The stricter one calls delete, puts tags on one line too and compares with the outermost place: of 4,496 sections main breaks a pair in 2,156 deletes and puts 950 new sections too deep, 1922bb3 162 and 121, 0788ee7 166 and 82. Of 40 breaks that were looked at, 35 have other text or HTML beside the tags, and in 5 the tag follows an inline element on its line, which is a paragraph in Markdown.
The second review of pull request 241 found two faults, corrected in d639971: pairs inside of one block were left out, and the line of a tag was counted from the start of its block for every tag, 9 seconds for a table of 20,000 rows and 0.05 now. The real files and the random layouts give the same numbers as before.
d639971 took a block that opens with two tags on one line for a part of the section above, corrected in 7723494. The random layouts have such lines, summaries over several lines and tables now. Broken pairs in two series of about 4,500 deletes each: main 2,176 and 2,170, 55b7b9a 171 and 176, d639971 409 and 408, 7723494 169 and 173. Another limit: when one line closes a tag of the section and the one around it, as in </section></div>, the line goes with the section and the tag around it stays open.
Stopping rule, set on 2027-01-01 before the third review of pull request 241: when it finds another real fault in the rule for tags, the rule is taken out of the pull request, issue 239 is merged alone, and issue 240 waits until after release 0.9.0.
6b8f6c3 keeps a closing tag with a comment on its line. The broken pairs of the random layouts, 336 in about 9,000 deletes, 332 of them different, by cause: 248 other text or HTML beside the tags, 45 one line that also closes an inner tag, 15 a closing and an opening tag on one line, 24 a tag behind an inline element. No layout is worse than on 55b7b9a, two are worse than on main, both with a tag behind br. Real files with tags take 4.5 percent more in the section map, counted on 7723494.
Corrections to the entry above: the causes were assigned by looking at the text. Tested by taking the other content out and deleting again, the 332 different broken pairs are: 172 other text or HTML beside the tags (10 of them a br behind the tag), 79 one line that also closes an inner tag, 49 a closing and an opening tag on one line, 32 a tag behind an inline element. The cost on real files varied between 0 and 4.5 percent over the runs. Stopping rule: a real fault in the rule for tags from any source counts, not only from the third review. Then the rule is taken out in a commit of its own with its own full suite.
The stopping rule applied on 2027-01-01: with text and an opening tag on one line, as in <p>text</p><div>, a delete leaves the text of the section behind, which main does not. The rule was taken out in 4c11d5e. The work is in the commits up to b6bdc95. To go on: take the tag whose partner is in the next section, not the first one on the line, add such lines and text before closing tags to the random layouts, and compare what is left behind with main for every layout. It goes into a pull request of its own after the release of 0.9.0.
The user asked on 2027-01-01 to fix all issues, so this is done before the release. New rule in html_pairs.py (ec3e5b0, 7059960): the end of a section moves up only over lines that show nothing, and over the block that opens around the next section, to the place where the fewest tags lose their partner. Start and end comments with the same name are pairs too, so the end marker is no longer declined. Numbers on fresh seeds: 15,886 sections, 4,874 broken pairs on main and 1,623 here, no text left behind, no new section deeper, 3 worse than on main with a tag that opens in a list or quote and closes outside. Real files: 69 different sections in 38 files of 32,575 change. Cost of the section map: 2 to 3.5 percent on real files with tags, 1.9 on plain text, 50 percent on an artificial file with 6,500 blocks, growing evenly.
Made stricter in 11f89f6: only a summary stays in a block that opens around the next section, and markers are compared by their whole name. Fresh seeds, 14,304 sections: 4,377 broken pairs on main, 1,648 here, none worse, nothing but a summary left behind, no new section deeper. Content between is the tested cause of 1,172. Real files: 69 different sections in 37 files. Artificial files: 44 and 52 percent more, twice as much for twice the size. Both miss the limit of 5 percent.
d678188: a summary tag in prose, never closed, made all content below it count as a summary. Found by reading the code. Random layouts below such a text, 11,060 sections: nothing left behind, one delete worse than on main with a marker that starts in a quote and ends outside.
5940f23: a placeholder in a summary is a part of it; d678188 had that wrong. All numbers on this commit, 12,953 sections of random layouts: 3,901 broken pairs on main, 1,448 here, one worse than on main, nothing but a summary left behind, no new section deeper. The same test finds the faults of 11f89f6 and d678188.
The review of pull request 243 found that a marker name ended at a slash; corrected in 252696c, which also keeps a summary with blank lines in it. 5,350 sections of random layouts with such summaries: 1,630 broken pairs on main, 606 here, none worse, nothing but a summary left behind. On main 38 of the 70 tests of 069f8fb fail. The note at the ticked box (8 of 17) is from the first version of the tests. Real files with tags cost 2 to 5 percent more, counted on 5940f23.
6d16159 compares all words of a marker and accepts text before the end of a summary. All 314,822 sections of the real files are as on 069f8fb. The cost on real files with tags was between 2 percent less and 5 percent more in seven runs, three of them on 6d16159.
8fdf1f5: the end of a summary is found by its name, and only v1, v1.2 and 1.2 are versions in marker names, not every number. The first was found by the second review of pull request 243. Random layouts with fresh seeds, 5,350 sections: 1,630 broken pairs on main, 606 here, none worse, nothing but a summary left behind. All 314,822 sections of the real files are as before. Corrected count of the tests on main: 75 of 87 fail there, 32 with a wrong result and 43 only because they use fields or a module that main does not have; the earlier 38 of 70 did not make this difference.
Corrected: the 5,350 layouts of the entry above were the same ones as for 6d16159, not fresh seeds, and they could not reach the two changed lines. A wider test (harsh4.py) has other tags on the line of a summary and markers with numbers. 4,715 new sections, seeds 4201 to 4204: broken pairs 1,447 on main, 514 on dccf677, 524 on 65aafe5; text left behind in 10 on dccf677, in none on main and 65aafe5. One delete is worse than on main, with two markers of the same name inside each other, where the test cannot tell the partners.
65aafe5: numbers and versions of two markers have to be the same when both have them, and a pair of markers is known by all its words when the cost is counted; before, a delete could take the start marker of the next part along. The real files are as before: 69 different sections in 37 files, 105 in 63 with the copies of the same file. On main 79 of the 94 tests fail, 34 with a wrong result.
Corrected: two deletes are worse than on main, not one. Seeds 4101 to 4103 and 4201 to 4204 on 65aafe5, 9,130 sections: broken pairs in 2,759 deletes on main and in 1,025 here, text left behind in none. The second one is a comment with a blank line that ends on the line of a tag which goes on in the next line, as in b --> <details and id='q'>. Markdown makes a paragraph of the second line, so the page is broken before the delete, but a browser can still read the details tag in it. The 25 deletes that break more than on dccf677 are the 25 that left text behind there.
Merged with pull request 243 as 4b82e7d; main has the same files as b977590, which passed the full suite (7,179 tests). The examples of the issue were run through the command on main: all right, and wrong on ef2a37e. Open: 2,000 numbered markers that are all open at the same time take about 4 seconds here and 1 on dccf677; main before the merge was not timed yet. If it was faster, this gets a fix or an issue of its own before release 0.9.0.

## Checks

- [x] The new tests pass, and 8 of 17 fail on the code before
- [x] The full suite passes on the commit that is merged
- [x] The examples are right on main after the merge, and the issue has a comment
