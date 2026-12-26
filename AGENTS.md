# Working on PowerAgent

## Start each session

1. Read [docs/STATUS.md](docs/STATUS.md), especially the current state, assigned phase, and latest handoff. Use [docs/Table-of-Contents.md](docs/Table-of-Contents.md) to find the relevant specifications in the five numbered [docs](docs/) folders.
2. Read [MVP scope](docs/01-product-and-user-experience/MVP-Scope.md), the phase references, and the applicable [evaluation checks](docs/05-running-and-validating-the-application/Testing-and-Evaluation.md). The specifications define behavior. STATUS tracks progress and evidence.
3. Inspect the existing implementation, tests, and local changes. Verify prerequisites against the workspace. Preserve the owner's work and correct stale progress notes when the evidence warrants it.
4. Work on the phase or task the owner requested. A queued phase is a suggestion for the next session. Wait for an explicit implementation request before starting it. If a material requirement is unclear, explain the trade-off and ask before committing to that behavior.

## During implementation

- Mark the assigned phase in progress. Build and test it in small steps. Keep working within that phase if it takes more than one session.
- Follow the code layout in [Where the code lives](README.md#where-the-code-lives). Put new files in the matching folder, and update that table when folders change.
- Use disposable data and synthetic fixtures for routine tests. Keep private logs, personal excerpts, and credentials out of shared fixtures, reports, and handoffs. Follow the [deployment and privacy rules](docs/05-running-and-validating-the-application/Deployment-and-Privacy.md), including the verified manual copy before migrating existing user data.
- Keep design documents current. When an approved decision changes behavior, update every affected specification, its acceptance checks, and the index together. Distinguish proposals from decisions. Record implementation choices that later agents will need in STATUS.

## End each implementation session

1. Run the phase checks and relevant regression tests. Report actual commands, results, and any skipped checks with reasons. Leave incomplete or unverified work open.
2. Update [docs/STATUS.md](docs/STATUS.md) even when the phase remains unfinished. Synchronize the current state, roadmap, decisions, known issues, and verified commands. Replace the handoff with the changed files, evidence, remaining work, and first action for the next session.
3. Summarize the outcome for the owner. Stop at the assigned phase boundary unless the owner has explicitly requested further phases.
