---
trdd-id: 2DOP6MPG
title: Fork installers, fork version suffix and no-publish guard
column: complete
status: archived
created: 2026-12-16T23:43:42+0100
updated: 2026-12-17T14:20:38+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: feature
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-16T23:43:42+0100
implementation-commits: [a3ef597, 698c022, 459be2d]
---

# Fork installers, fork version suffix and no-publish guard

User order 2026-12-16, verbatim: remember that this is a independent fork of the original fastedit. careful to not publish it in place of the original upstream package! th only way to install it must be the install-fork script and the releases numbers must carry a fork suffix to not be confused with the same releases numbers of the upstream fastedit. the install-fork.sh script must always install the llm model and the full tree-sitter grammars for all languages. you used install-dev.sh, is this the same install-fork.sh script plus the development libs and dependencies? the call it install-fork-dev.sh instead. in both scripts must be clear that this is a remote (or local) installer of a fork.

## Approval log

- 2026-12-16T23:43:42+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-17T14:20:38+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## Acceptance checklist

- [x] install-fork.sh installs the model and all grammars, and offers no skip (checked on this Mac: model pull ran, grammar pack verified)
- [x] install-fork-dev.sh exists and works locally and remotely (dry runs and tests; a real run not done)
- [x] Release numbers carry +fork and PyPI uploads are blocked (0.8.0+fork installed; Private classifier)
- [x] Both scripts and the README say this is an installer of a fork; README rewritten
- [x] Merged as PR 82 and installed with install-fork.sh on the owner's machine
