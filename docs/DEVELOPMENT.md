# Work on the extension

Start with [Change, test and release](WORKFLOW.md) for the required workflow and the difference between local, live Zendesk and Store-build verification.

Use Node 24+ or Node 22.13+, Python 3 and Chrome 114+. Node is only needed for development checks; the extension itself runs in Chrome. Chrome 114 is the minimum because the custom Status picker uses the native Popover API.

## Run the checks

1. Run `npm ci --ignore-scripts --omit=optional` to install the pinned development tools.
2. Run `npm run check` for syntax, ESLint, runtime-resource validation and behavior regressions.
3. Run `npm run format` after editing, or `npm run format:check` to check without rewriting.
4. Reload this same project folder in `chrome://extensions`, then refresh an authorized test ticket after protecting its drafts.
5. Verify the changed behavior in Chrome and update the guide/current state. A passing fixture is not live Zendesk acceptance.

GitHub's Check extension source workflow runs formatting and the local checks on pushes/PRs. It has read-only repository access and does not deploy anything. The Pages workflow remains a separate manual action. Version tags use the separate [release workflow](release/TAGGED_RELEASES.md) to prepare ZIPs and a draft GitHub release.

## What the checks mean

| Check | What it catches |
| --- | --- |
| Syntax | Invalid JavaScript in runtime, tests and Node tooling |
| ESLint recommended | Undefined names, unused state, duplicate declarations and other likely errors; intentional empty catch blocks are allowed |
| Resources | Missing manifest entries, HTML links/scripts/styles, worker imports, runtime URLs and dynamic Harvest files; inline executable HTML handlers/scripts |
| Behavior regressions | Draft recovery/save races, closed status, title rules, copy escaping, theme lifecycle and native integration guards |
| Store preflight | ZIP contents, icon/screenshot dimensions, manifest references and checksum; not Google approval or a security certification |

## Packaged browser and screenshot checks

These checks build the Store ZIP, extract it, and load the real extension in a disposable Chromium profile. The test uses actual extension storage and scripts. All network requests are intercepted; it cannot read or change real tickets. Nothing uses your normal Chrome or Arc profile.

1. Install the pinned tools with `npm ci --ignore-scripts --omit=optional`. The optional macOS file watcher is not needed for these tests.
2. Install the test browser with `npx playwright install chromium --no-shell`.
3. Run `npm test` for the packaged browser behavior checks. It skips screenshot comparisons and runs the same checks as CI.
4. On macOS, run `npm run test:visual` to compare against the reviewed images. If a deliberate design change needs new images, run `npm run test:visual:update` and inspect every changed image before committing it.
5. Repeat affected extension behavior in real Zendesk, then check the published installation after Google approves the update.

During development, use `--grep` with a unique part of the test title to run the affected packaged case. For example, run `npm test -- --grep 'Ticket lists mirror'` for viewer badges or `npm test -- --grep 'ticket controls fit and work by keyboard'` for all three width cases. Add `at 999px` to the width filter to run just that case. Run the full suite before handing off a change.

The packaged suite also checks that saving a changed Status submits an empty reply once, waits for Zendesk's acknowledgement, and restores the exact rich draft. The fixture simulates CKEditor's data API and the native save acknowledgement.

Current cases: Appearance radio-option labels/icons, checked and keyboard-focus states, popup preview colors, hover preview without changing the page, Escape rollback, Off cleanup, preferences after a browser restart, preservation of native activity indicators without duplicate helper badges, and Closed status with stale composer controls and an unsent draft. Reply segmentation, single linked-number copying, optional in-scroll history, full Settings, theme-file validation and preview rollback have packaged cases too. Height-based images, quotes starting open with recoverable excerpts/export text, and an active-ticket export that finishes after popup closure are covered too. Nested theme cases also cover Light/Dark changes, literal native control schemes, sidebar/tab borders, disabled colors, late components, authored-color preservation and forced-colors cleanup. The small Appearance page reproduces observed native markup; it is not a copy of Zendesk. Draft/save failure cases remain in the separate behavior tests and live acceptance workflow.

Twelve synthetic baselines live in `tests/visual-baselines/darwin/`. They were reviewed with Playwright 1.56.1 / Chromium 141.0.7390.37 on macOS 26.7.3, at a 900 × 720 viewport and default scale. Use the same environment when comparing pixels. The GitHub browser job runs the semantic checks on Linux with `--ignore-snapshots`; it does not claim Linux/macOS pixels are interchangeable.

Test viewer avatars without a second agent with `npm test -- --grep "Ticket lists mirror open ticket viewers"`. The packaged test supplies native viewer data, switches between lists, and hides and shows the same list using class and inline style changes. For the live check, leave a test ticket open in your Zendesk workspace and ask another authorized agent to open it. Return to a list containing that ticket and check the avatar, its name on hover or Tab, and removal after the other agent leaves.

To test a specific ZIP, set `ZDH_TEST_PACKAGE` to its absolute path. `ZDH_TEST_BROWSER` optionally selects an already-installed test Chromium executable. Both still use the disposable profile. Old behavior was checked against the new assertions: native theme roots, literal control schemes, disabled text/background pairs and fixed-gray dividers fail before their fixes. The current package passes.

## Source boundaries

Keep runtime files in `src/`, icons in `assets/`, development commands in `scripts/`, tests in `tests/`, and prose/release assets in `docs/`. The store package includes only runtime `.js/.css/.html`, manifest and icons. It excludes source notes, tests, tooling and CHROMEWEBSTORE.md. No raw ticket data belongs in these folders.

`manifest.json` sets content-script order. `chrome.runtime.getURL` and dynamic registration use extension-root paths. HTML assets and service-worker `importScripts` use paths relative to their own files. Do not fix one by guessing the other's base; `tests/resources.cjs` checks all three cases.

`content/index.js` is still the coordinator for the save lifecycle and reading layout. Its Send/Status/Save stylesheet is now readable separately in `content/control-styles.js`. Further extraction of the save state machine should be its own behavior-tested change, not a side effect of moving files.

## Chrome guidance, applied to this project

Google's Chrome Extensions skill was installed from GoogleChrome/modern-web-guidance. Installed from https://github.com/GoogleChrome/modern-web-guidance, skills/chrome-extensions; upstream main at review: `4dd968349e54ca45a05dd5c818fb035c9054b022`. Apply relevant guidance against current API documentation, rather than treating every generic example as a requirement to add APIs or permissions.

- Full Settings uses `options_ui` with `open_in_tab` and `runtime.openOptionsPage()`. Both Settings and popup consume one shared theme-picker module. No extra permission is needed.
- Manifest V3, packaged scripts, synchronous worker event registration, explicit async response lifetimes, existing real icons, scoped hosts and optional Harvest consent are retained.
- Host permission already allows reading the matching Zendesk tab URL. General `tabs` access is unnecessary; Chrome's API reference explicitly documents this alternative.
- Settings and held drafts use durable Chrome storage. The Harvest promise queue and per-download completion listeners are transient coordination, not durable product state. A worker restart must not be interpreted as a confirmed save/download. Local tests cover interrupted native saves; this pass does not claim an independent worker-termination experiment.
- The content coordinator batches reconciliation with requestAnimationFrame. Large received-message scans are cached; long-ticket responsiveness still needs real-ticket observation rather than a universal performance claim.
- Existing callback-style Chrome download handling remains because its tested completion/timeout contract matters. New orchestration should prefer async/await; a style migration must preserve response/lifetime behavior.
- The user requested quiet success feedback. Do not add toasts from generic context-menu examples. Keep errors, recovery instructions, draft conflicts and Undo visible.

A `.then()` or local variable is not by itself a broken extension. Check its actual role and lifetime. No DevTools MCP installation or broader browser permission was added for this review.

## Pinned development dependency

ESLint 10 is used with its recommended rules. `minimatch` is overridden to 11.0.8 because the ESLint dependency range resolved to a version with an npm advisory during this pass. This is development tooling and never ships in the extension. Remove the override after upstream dependencies resolve to a reviewed fixed version. The resulting `npm audit` reports zero vulnerabilities at the time of this review.

## Official references

- [Chrome agent setup](https://developer.chrome.com/docs/extensions/ai/build-with-ai).
- [Tabs permissions, including host-scoped access](https://developer.chrome.com/docs/extensions/reference/api/tabs#permissions).
- [Service-worker lifecycle](https://developer.chrome.com/docs/extensions/develop/concepts/service-workers/lifecycle).
- [Options pages](https://developer.chrome.com/docs/extensions/develop/ui/options-page) and [openOptionsPage](https://developer.chrome.com/docs/extensions/reference/api/runtime#method-openOptionsPage), checked November 12, 2026.
- [Content-script isolated world](https://developer.chrome.com/docs/extensions/develop/concepts/content-scripts).

This is a focused architecture/tooling review, not a certification of every Chrome/Web Store policy or an accessibility/security audit. Screen-reader testing, first-permission acceptance and Store submission remain in TASKS.md.

## Local review app

`Start Local Review.command` starts `scripts/local_review.py` and opens the browser. The server binds loopback, checks Host/Origin and a per-launch request token, and accepts only the documented static/download paths. One job runs at a time; the browser polls progress. Raw chosen input stays in memory and completed outputs use private local folders. No ticket data belongs in tests or Git.

`npm run test:local` runs redaction/media checks and request/job/output tests with a fake processor. It does not load Ollama models. Separately check a fictional ticket with actual models, then an authorized local export, and review the facts and privacy. `python3 scripts/process_ticket.py --check` checks installed model availability. The local UI uses `textContent` for model output; never render generated HTML.

The development ZIP includes the launcher, UI and processor; the Store ZIP excludes them. Packaging preserves the launcher’s executable bit. Use [the local review guide](DOCUMENTATION_HANDOFF.md) for setup and data limits.
