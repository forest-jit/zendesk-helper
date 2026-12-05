# Current state

## Versions

- **Development build v0.7.15.** Loaded in the existing unpacked Chrome installation. Live Chrome verified viewer avatars on **Following**, including hover and removal when a viewer left. Helper is Off with Midnight selected. The [packaged feature guide](../src/guide/guide.html) covers viewer avatars on Following. Source checks and all 25 packaged browser tests and screenshot comparisons passed. The [Notion team guide](https://app.notion.com/p/41618a28418d81e5a7e6c239ce3d3899) has a v0.7.12 Settings screenshot with sample data.
- **Store build v0.7.8.** Use the [README](../README.md) or the labeled Store instructions in Notion for this version.
- **Store candidate v0.7.15.** The tagged GitHub draft and both ZIPs are verified. The v0.7.13 review was canceled. The publisher reports submitting v0.7.15 after the listing was saved. The public listing still shows v0.7.8. The [Store readiness record](../CHROMEWEBSTORE.md) links the draft and tracks the remaining publisher steps.

## Resume work

- Start from the latest `main`. Read the [workflow](WORKFLOW.md) and use [TASKS.md](../TASKS.md) for the queue and acceptance evidence. The [Store upload workflow](../.github/workflows/store-upload.yml) passed local checks. [Publisher access and a live pilot](release/STORE_UPLOAD_DESIGN.md#configure-the-pilot) are pending. The [release skill](../.agents/skills/prepare-store-release/SKILL.md) can verify the tagged ZIP for manual upload in the meantime.
- Use Node 24 and Python 3. Follow the [development guide](DEVELOPMENT.md) for source, package, and browser checks.
- Use the [presentation runbook](PRESENTATION.md) for the demo and the [moving-computer guide](MOVING_COMPUTERS.md) for setup on another Mac. The [previous handoff](https://github.com/forest-jit/zendesk-helper/blob/e01575803a7cb9804cca8c077b68b35b70630f92/docs/CURRENT_STATE.md) retains the detailed evidence.
