# Zendesk Helper workflow setup

Follow [Change, test and release](../docs/WORKFLOW.md) and the [repository instructions](../AGENTS.md).

## Checkout and review

- [forest-jit/zendesk-helper](https://github.com/forest-jit/zendesk-helper) is public. The local Orca Git workspace is `~/Zendesk Helper/zendesk-helper` on the Mac (`--environment local`). Use the workspace address from `orca worktree ps --json` on this installation.
- [TASKS.md](../TASKS.md) is the implementation queue. Keep one task in progress. Staff reports stay on the Internal Tools board. Use synthetic examples in public issues and PRs. [Contribution guide](../CONTRIBUTING.md)
- Open reviewed changes against `main`. Forest reviews fixes before merging. GitHub's public endpoints reported `main` as unprotected and returned no active branch rules during setup. Apply the maintainer review gate and verify CI on the actual PR revision.
- The setup coordinator is Codex in the local Orca chat. Codex was the only agent Orca reported installed locally. For T80, Forest selected GitHub account `forest-jit`. Verify the login with `gh auth status --hostname github.com` and `gh api --hostname github.com user --jq .login`, then verify its repository role before writes.

## Install and check

Use Node 24, Python 3 and the committed npm lockfile. The manifest and release notes report source version 0.7.12.

```sh
npm ci --ignore-scripts --omit=optional
npm run format:check
npm run check
npx playwright install chromium --no-shell
npm run test:visual
```

- [Check extension source](../.github/workflows/check.yml) runs on branch pushes and PRs. The `check` job runs formatting and aggregate checks on Node 24. The `browser-regressions` job uses Python 3.13 and runs `npm run test:visual -- --ignore-snapshots` on Linux. Baseline `572acbb75fff8ed8a7c3b0c9ed39aac966537e83` passed both jobs. [GitHub Actions run](https://github.com/forest-jit/zendesk-helper/actions/runs/43521333338)
- Packaged browser tests use synthetic pages and a disposable Chromium profile. Review screenshots on macOS and follow the repo workflow for any live Zendesk or Store acceptance. Keep real tickets, drafts, credentials, exports and browser profiles out of worker inputs. [Development guide](../docs/DEVELOPMENT.md)
- Clean-checkout verification used macOS 26.7.3 arm64, Node 24.23.0, npm 11.21.3 and Python 3.9.6. Install, formatting and aggregate checks passed. npm audit reported a critical Windows advisory in transitive development dependency `cross-spawn`. [GitHub advisory](https://github.com/advisories/GHSA-ghv9-86vm-4v8m)
- The first macOS packaged run passed 16 of 17 cases. The segmented reply control measured 1 px of left inset against a 16 px minimum. The case passed five focused repeats. All 17 passed in both the run without snapshots and the full macOS rerun. The cause of the initial failure is unresolved.
- The kit's three smoke tests passed. In a disposable clone of this repository, the installed scope checker accepted an empty claim and the original setup diff with its matching claim. It rejected a commit that added an extra file.

## Release and authority

- The deployment and listing hold is active. A version tag prepares a draft GitHub release with checked ZIPs and checksums. An authorized Store publisher separately uploads the matching Store ZIP and submits it for review after the hold is lifted. Verify the approved revision and a fresh Store installation. GitHub Pages publication uses its own manual workflow. [Release guide](../docs/release/START_HERE.md)
- For T80, Forest approved one Codex worker, pushing `setup/agentic-workflow` and opening a draft PR. The coordinator owns branch writes. The worker checks the committed setup in an isolated worktree with an empty write claim.
- Merge, production, paid fallback, and additional dispatches require separate authority. Keep the one-item queue limit. Keep credentials on the project host under the approved account.

## Resume an approved pilot

Orca lists GitHub PR and CI events on this host. Project bot ownership, connector access and repo delivery remain unverified. Use one PR watch only after the coordinator can verify those and has an approved PR. Until then, resume manually.

1. Link the `TASKS.md` item from the PR. Record the PR URL, full reviewed base and head, exact-path claim location and pending gate in a coordinator-controlled checkpoint outside the worker checkout.
2. Reopen this project's Orca chat and send `Resume task <ID> for <PR URL> at <full head SHA>. Review the pending gate on the task.`
3. Re-read the PR, fetch its live refs and compare the current base and head with the claim. Run the reviewed copy of `.agent-workflow/check_scope.py` with that claim and the current full head. Verify both CI jobs on the revision they tested, Forest's review and the task's acceptance evidence. Record a new checkpoint if anything is pending. Reuse the existing task and watch on repeated wakes.
