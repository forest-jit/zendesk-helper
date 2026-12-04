# Current state — 2026-12-03

## Development handoff

- Zendesk Helper documentation now starts with published v0.7.8 in the GitHub README and Notion team guide. The shorter in-app guide is source-only until a later Store update. The release hold remains in effect; see T83 in [TASKS.md](../TASKS.md).

- The development baseline is `origin/main` at `96eb604`, the PR #2 handoff merge. T80 is done. The workflow and Ubuntu 24.04 browser-runner pin are merged, and both post-merge CI jobs passed, including all 17 packaged browser tests. [PR #1](https://github.com/forest-jit/zendesk-helper/pull/1) · [Post-merge CI](https://github.com/forest-jit/zendesk-helper/actions/runs/47217136731)
- Open `~/Zendesk Helper/zendesk-helper` in Orca. Read [AGENTS.md](../AGENTS.md), [WORKFLOW.md](WORKFLOW.md) and [TASKS.md](../TASKS.md) before editing. Keep one task in progress. The live presentation rehearsal is complete. See TASKS.md for the queue.
- Use Node 24 and Python 3. Run `npm ci --ignore-scripts --omit=optional`, `npm run format:check` and `npm run check`. Follow the [development guide](DEVELOPMENT.md) for packaged browser checks. Verify the current Chrome install and drafts before resuming any live acceptance.
- `npm test` passed all 21 packaged browser behavior checks locally, including the draft-safe Status save and keyboard layout checks at 999, 1100, and 1280 CSS pixels. `npm run test:visual` includes the macOS screenshot comparisons. See T82 and T84 in [TASKS.md](../TASKS.md).
- Orca's GitHub event connector for this project is still unverified. Use the manual checkpoint for future approved pilots until event delivery is verified. [Project card](../.agent-workflow/PROJECT.md)

## Device handoff on November 13

Scope was Zendesk Helper and this chat only. Forest declined retention of the private testing artifacts, then explicitly approved moving the local project and test files to Trash. The project checkout, chat work/outputs, local AI reviews and temporary backup staging were moved; the original working paths are absent. The verified project reviewer was stopped. Other projects, browser profiles, credentials, shared tools and the global model cache were left alone.

The source, presentation runbook, task queue, current state and project writing skills are preserved in GitHub. All 211 tracked files were verified against their remote hashes/modes at the handoff checkpoint. No private screenshots, draft backups or AI outputs were uploaded. Historical local evidence paths below refer to the disposed working files and are not required for restoration.

[Computer handoff in Notion](https://app.notion.com/p/41718a28418d8175ae05f197cefe5ad8) and [presentation notes](https://app.notion.com/p/41718a28418d8149bdf2eed99b89fd41) were saved and read back. The source is cloned on the replacement Mac and registered in Orca. The [project card](../.agent-workflow/PROJECT.md) records the setup checks and pilot gates. [Moving-computer instructions](MOVING_COMPUTERS.md) explain browser-state restoration.

This was recoverable Trash cleanup, not secure device erasure or a backup of browser profiles/full chat history. Use the company’s normal device-return process. Deployment remains on hold.

## Presentation priority after handoff

Forest resumed for a 15–20 minute presentation. Prioritize the demo and speaker preparation; defer the remaining fixes and external checks until afterward. Deployment remains on hold.

The [presentation runbook](PRESENTATION.md) has the 15-minute demo and fallback. On December 3, Chrome’s Jones IT profile loaded one unpacked v0.7.12 copy from this checkout (ID `foopmnmgcahhllabbedopkhkogfhgehm`). On #209867, Command–Enter in Status saved Open → Pending → Open and restored the rehearsal draft after both saves. After clearing the rehearsal text and refreshing, Open persisted, both drafts were empty and Save changes was disabled. The ticket remains open in Public reply.

History expansion and reply switching worked live. Chrome retained Zendesk default theme, and the Harvest settings path was available with styling off. Use the fallback in the runbook if Harvest styling is unavailable during the presentation. Node 24.22.3 and Python 3.9.6 passed formatting, source checks and all 17 packaged Chromium tests, including macOS snapshot comparisons.

## Deployment is on hold

Forest kept the deployment and listing hold in place when approving PR #1. Keep uploads, submissions, listing changes, release tags and publication on hold. The last recorded Store/GitHub drafts are v0.7.11. The v0.7.12 source is on `main`, where ordinary branch pushes run source checks. Feature commit `98bc1bb` passed both source CI jobs. [Feature CI](https://github.com/forest-jit/zendesk-helper/actions/runs/43450758622)

**Last verified Store version: v0.7.8**, ID `bbhdbfdfidlfihbbohohdndpppibgogf`, used in Arc. **Current source: v0.7.12**, matching the manifest, package and lockfile. The previous Chrome unpacked install showed v0.7.12 after reload, with ID `pfgmgihalnopfhgaodnopkeejgofenba`. Verify the loaded version separately on the replacement Mac.

The 0.7.11 tag points to `a1331b2`. Source CI 43389692281 and tagged build 43389694785 passed. The draft GitHub release has its ZIPs, checksums and notes. The last Store check showed draft 0.7.11, published 0.7.8 and the old listing images. Keep that package in place while the hold is active.

## What changed locally

- Recognized quoted emails start open. Boundary explanations, Hide/Show quoted email and an excerpt identify the hidden section. No deduplication claim. Simplify was removed because broad layout resets did not reliably help.
- Images become previews only above 320 CSS pixels at authored displayed height. Short banners/logos and wide, short screenshots keep native display/click behavior. Source/width/load changes reconcile bindings; preview clones no longer duplicate IDs.
- Composer mode controls have 12px vertical/16px horizontal header inset and 32px minimum buttons. Four-sided style acceptance is now required in WORKFLOW/AGENTS/DESIGN. Closed tickets also get native jump suppression and divider removal without needing a composer.
- Popup Export ticket uses the active ticket, hands off synchronously to the worker, and rechecks sender/tab/URL. Closing the popup does not cancel capture/download. Settings chooses a target only for temporary preview/manual title selection.
- A separate local reviewer opens from Start Local Review.command. It accepts a chosen export, uses downloaded Ollama models, and produces one summary/conclusion with actions, verification, documentation candidates and supporting excerpts. Source text is available for comparison. No automatic Notion publication.

## November Chrome evidence

Read-only #205358: logo143×16 and banner750×71 stayed inline, quote started open, Hide showed an excerpt, and Show restored exact original source text. Other long samples with 16,20 and 74 rendered messages had no supported boundary and remained intact. Important forwarded correspondence is not presumed redundant. Collapsed/expanded history scrolling after dwell showed no visible See oldest/newest. Closed frame border measured 0px; helper Send/Save stayed absent. No customer fields, messages or timers were changed.

#209867: Blush and Deep Purple, public/internal mode, native header padding and 1100×850 layout checked. Narrow layout had no horizontal overflow. Off restored the native selector, and On restored the segmented control. Both rich drafts matched their private pre-reload backups after the final refresh. Final preferences: Blush, On, shared draft on, latest-five on, automatic title on, existing Harvest styling on. Public reply restored; Priority Normal/Status Open and Save disabled. Harvest remained idle 0:00. No save or send was needed this turn. Other owner-open ticket tabs were not refreshed.

Actual toolbar export of #205358 finished after popup closure:27 messages,10 image references,8 captured. This Chrome profile renamed the requested filename to a generic numbered JSON; a synthetic direct downloads API call reproduced that independently of helper logic. The isolated packaged browser preserves requested names. T77 tracks the environment issue; instructions explain the renamed file. The synthetic test file was removed after verifying its contents.

## November local AI acceptance

Ollama already had `mistral:latest` and `qwen2.5vl:3b`; no models were installed. A fictional case and real local export were processed. Real browser upload, progress, refresh/reconnection, evidence viewer and Markdown download passed. Final run: 27 messages,8 images read,2 unavailable decorative references. Downloaded Markdown matched the server result.

Real output exposed shifted citations, a pending follow-up classified as verification, card-tail/expiry leakage and verbose image notes. Exact-excerpt validation now matches originals, corrects only a unique literal source match, and rejects unmatched quotes. Pending-work verification is omitted with a review note. Known card/expiry patterns are scrubbed and regression-tested; original pixels still reach the local vision model. The final checked output omitted the known leaked card/expiry details. This is not proof of complete anonymization or factual accuracy. Image notes remain unverified, and some public-message visibility metadata is Unknown rather than guessed.

Raw upload stays in server memory; private review folders/files remain local. The server binds 127.0.0.1, checks Host/Origin and a per-launch token, allowlists files/downloads, and runs one job at a time. The development ZIP includes the executable launcher and local app; the Store ZIP excludes them. The local server was stopped after acceptance; reopen the launcher to use it.

The private evidence, email walkthrough, generated reviews and reviewed Notion candidate were kept outside Git during the November checks. The old local paths were cleared during the device handoff. Keep customer content and captures out of public release assets.

## Checks and documentation

The lockfile now resolves ESLint’s transitive `cross-spawn` dependency to 7.1.2. A clean install, npm audit, formatting, source checks and all 17 packaged Chromium tests passed. All 37 Store ZIP entries matched `origin/main` byte for byte. [Advisory](https://github.com/advisories/GHSA-ghv9-86vm-4v8m)

`npm run check`, formatting and diff checks pass. Seventeen packaged Chromium cases and twelve reviewed macOS snapshots pass, including height-based images, quote preservation/raw export, popup closure, native state/draft guards and theme cleanup. Offline local tests cover privacy, exact excerpts, shifted references, pending verification, request boundaries, disconnected jobs and allowlisted downloads. These tests do not establish every future Zendesk/email/model case.

Local Store/development ZIPs and checksums were built and Store preflight passed. The development launcher retains its executable bit; local AI is absent from the 37-file Store package. Nothing was uploaded. Impeccable’s CSS scan is limited to regex rules; rendered local-review scans at desktop and narrow widths supplement actual visual checks. Initial long-line findings were fixed rather than waived.

README, packaged guide, feature walkthrough, code tour, email/local-processing guides, workflow, policy, reviewer/Store source and five Notion pages were updated and reviewed with the humanizer/ADHD rules. Historical changelog entries and archives remain historical; this was not a rewrite of archived documents. Static public-site drafts were regenerated locally, not deployed. TASKS.md is the only implementation queue; the repository workflow is canonical and Notion is its team-facing summary.

## Remaining boundaries

T61: fresh real Harvest first-grant/cancel/reopen/revoke acceptance in Chrome and Arc. Existing granted access and regressions are not that check. T55: coworker Notion create/own-card edit/screenshots. T05: real screen-reader acceptance. T09: organization rollout/allowlisting. T60: intermittent Arc→Chrome focus report remains unreproduced. T71: native context/app navigation redesign is deferred. T77: environment-specific JSON download names. T62: release hold.

Use only #209867 for authorized edits/saves/sends. Protect both drafts before refresh. Never overwrite a different destination or start Harvest timers for styling. Storage/access differ by browser/profile and extension ID.

Origin: https://github.com/forest-jit/zendesk-helper. Preserve prior approved tags/assets and restore the owner’s GitHub identity after any future push.

[Team guide](https://app.notion.com/p/41618a28418d81e5a7e6c239ce3d3899) · [Workflow](https://app.notion.com/p/41618a28418d81d0833deae74b796d30)
