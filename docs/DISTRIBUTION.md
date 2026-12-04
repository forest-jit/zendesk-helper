# Install and update the team pilot

The [Chrome Web Store](https://chromewebstore.google.com/detail/jones-it-zendesk-helper/bbhdbfdfidlfihbbohohdndpppibgogf) has published **v0.7.8**. The repository contains newer source; deployment remains on hold. The [team guide](https://app.notion.com/p/41618a28418d81e5a7e6c239ce3d3899) is the installation and daily-use guide for coworkers.

## Install the published version

1. Confirm that the person has a Jones IT Zendesk agent account and company approval to install the extension.
2. Send the Store link above. Ask them to set Zendesk **Appearance → Light mode** while they use v0.7.8.
3. Have them open a ticket, turn the helper **On**, and open **Help & feature guide** from its popup.

Chrome installs approved Store updates automatically. Before refreshing a Zendesk tab after an update, protect any unsent drafts. Check the version shown in Chrome; a GitHub push does not update the Store.

## Test an unpacked build

Use a separate browser profile when possible. The unpacked build and Store installation have different IDs, settings, draft recovery copies, and optional permissions.

1. Unzip the development package to a stable folder.
2. Open `chrome://extensions`, enable Developer mode, and choose **Load unpacked**. Select the unzipped folder.
3. Disable the Store copy in that profile so both copies do not run on the same Zendesk page.
4. Open an authorized test ticket and confirm the loaded version. Test the affected task using [the development guide](DEVELOPMENT.md).

To update an unpacked build, replace the files, reload the extension in Chrome, and refresh Zendesk after protecting drafts. To return to the Store version, disable the unpacked copy and check the Store copy's settings.

Raw ticket exports and draft recovery files can contain customer information. Keep them in approved locations. The separate [local reviewer](DOCUMENTATION_HANDOFF.md) requires its own setup and human review before sharing a draft.

## Prepare a Store update

Follow [release preparation](release/START_HERE.md), [the tagged release procedure](release/TAGGED_RELEASES.md), and [the Store record](../CHROMEWEBSTORE.md). A new package needs Google review. Do not upload, submit, change listing images, or publish while the owner's release hold is active.

The organization controls installation approval and managed rollout. An unlisted Store link is not an access restriction. Keep customer data out of listing images and reviewer examples.
