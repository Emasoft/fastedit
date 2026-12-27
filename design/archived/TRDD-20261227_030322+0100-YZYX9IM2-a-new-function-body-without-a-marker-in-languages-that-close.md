---
trdd-id: YZYX9IM2
title: A new function body without a marker in languages that close a function with a brace or end
column: complete
status: archived
created: 2026-12-27T03:03:22+0100
updated: 2026-12-27T21:11:20+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: feature
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T03:03:22+0100
implementation-commits: [0535c72, 9482610]
---

# A new function body without a marker in languages that close a function with a brace or end

Split from issue 201. In the library a snippet that is only a new body, with no keep-marker and no old line, goes to the merge model in TypeScript, JavaScript, Java, Swift, Kotlin, C#, Rust, Go, PHP and Ruby. The MCP tool description says to send just the new body. Python takes it as the whole new body already. A prototype puts it in the place of the old body without the model, right at every indentation in ten languages (scripts_dev/fe92/201/apply.py, git-ignored). To decide first, with the real model: what it writes for such a snippet today. A forgotten keep-marker would then replace the whole body, with the note about removed lines as the only hint.

## Approval log

- 2026-12-27T03:03:22+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 226 (1998c08). Full suite on 26df68b: 6,371 passed, 0 failed. The examples were checked on main.
- 2026-12-27T21:11:20+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 226, full suite green, examples checked on main.

## Acceptance checklist

- [x] The real model was asked for such a snippet in at least three of these languages, and its answers are written down.
- [x] The default is decided on these answers, and the tool description says the same as the code.
- [x] When the default changes, a test shows the note about the removed lines, and the full suite is green.

## Findings

- 2026-12-27 — The real model (mlx-8bit) was asked for ten snippets without a marker, on the code with issues 202 and 206. It tells two readings apart. One guard line in TypeScript and Go, and an if block in Kotlin, it puts above the old body, and these edits are written. A whole new body in TypeScript, Java, Go, Rust and Kotlin it takes as the new body, with the old lines gone, and then the check of fastedit refuses the answer because lines are missing.
- 2026-12-27 — So the prototype that always replaces the body would be wrong for a guard line. A better rule: when the answer of the model is the function with the new body, as the prototype composes it, write that and give the note about the removed lines. The model decides, and the composed text checks it. An answer with other changes is refused as before.
- 2026-12-27 — More answers of the real model. Elixir: a guard line is put above the old body and written; a whole body and a case block are refused after two answers, the file stays as it was. Python, asked directly because the code does not ask: if not x with a return is put above the old body, the single line guard() replaces the whole body. The exact Kotlin example of issue 201 comes back with invented functions. So the model alone is no safe judge of a one-line call either; the composed text has to check it, and the note about removed lines stays needed.
- 2026-12-27 — Decided and built in 0535c72: the model decides, the composed function is written, and the parser keeps three kinds of snippet from ever replacing the body. The real model, asked once per case, kept the old body for all 12 additions in realistic functions (one refused) and wrote 16 of 18 whole bodies; the other two left the file unchanged.
- 2026-12-27 — Merged with pull request 224. Box 2 stays open: the MCP tool text promises a note about the old lines that are gone, and no note comes when only one old line was replaced. The corrected text is a draft for the next pull request.
