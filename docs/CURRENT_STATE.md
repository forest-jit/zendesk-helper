# Current state

## Versions

- **Source candidate v0.7.16.** The full-size image preview keeps keyboard focus inside the dialog and returns it to the image that opened it. Local packaged behavior and macOS visual checks passed. Signed-in Chrome and fresh Store-install verification remain open in T97. [PR #22](https://github.com/forest-jit/zendesk-helper/pull/22)

- **Development build v0.7.15.** Loaded in the existing unpacked Chrome installation. Live Chrome verified viewer avatars on **Following**, including hover and removal when a viewer left. Helper is Off with Midnight selected. The [packaged feature guide](../src/guide/guide.html) covers viewer avatars on Following. Source checks and all 25 packaged browser tests and screenshot comparisons passed. The [Notion team guide](https://app.notion.com/p/41618a28418d81e5a7e6c239ce3d3899) has a v0.7.12 Settings screenshot with sample data.
- **Store build v0.7.15.** The December 5 handoff recorded v0.7.15 on the public listing. A later signed-out check redirected to the Store home page. The tagged GitHub draft and both ZIPs are verified. A fresh Store install and its live checks remain open under T62. Use the [README](../README.md) and the installed Feature guide for current steps. See the [Store readiness record](../CHROMEWEBSTORE.md#current-update).

## Resume work

- **Viewer avatars v0.7.17 review candidate.** T102 covers Agent Home, Views, and ticket search results. Live checks with two authorized agents and fresh Store-install verification are pending. [Review scope and acceptance](../TASKS.md#inbox)

- The development ZIP offers **Review evidence manually** in Local Review, even with Ollama stopped. Mac Vision OCR is optional. The Store payload stays the same. Staff setup, reviewer effort and private Notion import remain open under T92. [Local Review guide](DOCUMENTATION_HANDOFF.md)

- Start from the latest `main`. Read the [workflow](WORKFLOW.md) and use [TASKS.md](../TASKS.md) for the queue and acceptance evidence. The [Store upload workflow](../.github/workflows/store-upload.yml) verified publisher access with [a read-only GitHub run](https://github.com/forest-jit/zendesk-helper/actions/runs/47542573487/attempts/2). The first live upload awaits authorization for a future tag.
- Use Node 24 and Python 3. Follow the [development guide](DEVELOPMENT.md) for source, package, and browser checks.
- Use the [presentation runbook](PRESENTATION.md) for the demo and the [moving-computer guide](MOVING_COMPUTERS.md) for setup on another Mac. The [previous handoff](https://github.com/forest-jit/zendesk-helper/blob/e01575803a7cb9804cca8c077b68b35b70630f92/docs/CURRENT_STATE.md) retains the detailed evidence.
