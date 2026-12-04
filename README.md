# Jones IT Zendesk Helper

A Chrome extension for working in Jones IT Zendesk. It runs on `itjones.zendesk.com/agent/` pages with your existing Zendesk account.

## Use the published extension

The Chrome Web Store currently has **v0.7.8**. These steps match that version.

1. [Install Jones IT Zendesk Helper](https://chromewebstore.google.com/detail/jones-it-zendesk-helper/bbhdbfdfidlfihbbohohdndpppibgogf).
2. In Zendesk, select your profile picture → **Appearance → Light mode**. Choose Light mode explicitly.
3. Open a ticket, click the extension icon in Chrome, and turn the helper **On**.
4. Open **Help & feature guide** in the popup for instructions that match your installed version.

For everyday work:

- **Read a long ticket:** Select **Show older messages** to expand the loaded conversation. **Show latest 5 messages** returns to the short view.
- **Reply or add a note:** Choose **Public reply** or **Internal note** beside the reply box. Check the selected mode before you click **Send**.
- **Save fields without sending:** Change a sidebar field, then click **Save changes**. Your text draft stays in the reply box. A queued attachment must be sent or removed first.

Command + Enter sends when your cursor is in the reply box. In the ticket sidebar, it saves field changes instead.

The [Jones IT team guide in Notion](https://app.notion.com/p/41618a28418d81e5a7e6c239ce3d3899) covers installation, common tasks, themes, and help. Report a problem through [Internal Tools](https://app.notion.com/p/41618a28418d8148b816ec7c3bd7d641). [Privacy policy](docs/release/PRIVACY.md).

## Work on the source

`manifest.json` identifies the source version. It is **v0.7.12** in this repository; that interface has not replaced the published v0.7.8 Store build. The release is on hold. Do not use source-version instructions to explain a coworker's Store installation.

1. Read [AGENTS.md](AGENTS.md), [the workflow](docs/WORKFLOW.md), and [the current state](docs/CURRENT_STATE.md).
2. Install Node 24 and run `npm ci --ignore-scripts --omit=optional`.
3. Run `npm run check`. Use [the development guide](docs/DEVELOPMENT.md) for packaged browser checks and live acceptance.

[TASKS.md](TASKS.md) is the implementation queue. [CODE_TOUR.md](docs/CODE_TOUR.md) maps the source. The [feature walkthrough](docs/FEATURE_WALKTHROUGH.md) explains how the source build works; the packaged [feature guide](src/guide/guide.html) gives its user instructions. [CHANGELOG.md](CHANGELOG.md) records changes.

For a release, start with [release preparation](docs/release/START_HERE.md). The separate [local ticket reviewer](docs/DOCUMENTATION_HANDOFF.md) is an optional tool for turning exported JSON into a draft for human review. The Store extension does not install it.
