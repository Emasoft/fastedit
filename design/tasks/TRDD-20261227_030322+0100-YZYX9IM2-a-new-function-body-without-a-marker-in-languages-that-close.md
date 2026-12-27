---
trdd-id: YZYX9IM2
title: A new function body without a marker in languages that close a function with a brace or end
column: todo
status: tasked
created: 2026-12-27T03:03:22+0100
updated: 2026-12-27T03:13:52+0100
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
---

# A new function body without a marker in languages that close a function with a brace or end

Split from issue 201. In the library a snippet that is only a new body, with no keep-marker and no old line, goes to the merge model in TypeScript, JavaScript, Java, Swift, Kotlin, C#, Rust, Go, PHP and Ruby. The MCP tool description says to send just the new body. Python takes it as the whole new body already. A prototype puts it in the place of the old body without the model, right at every indentation in ten languages (scripts_dev/fe92/201/apply.py, git-ignored). To decide first, with the real model: what it writes for such a snippet today. A forgotten keep-marker would then replace the whole body, with the note about removed lines as the only hint.

## Approval log

- 2026-12-27T03:03:22+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Acceptance checklist

- [ ] The real model was asked for such a snippet in at least three of these languages, and its answers are written down.
- [ ] The default is decided on these answers, and the tool description says the same as the code.
- [ ] When the default changes, a test shows the note about the removed lines, and the full suite is green.
