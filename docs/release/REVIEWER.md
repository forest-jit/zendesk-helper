# Reviewer test instructions

Paste the approved access details into Google's restricted test-instructions field, not the public listing or repository. This document contains no credentials.

## Access the working environment

This extension is limited to `https://itjones.zendesk.com/agent/` and requires an authenticated, authorized Zendesk agent account. The publisher must arrange company-approved reviewer access, including any SSO/MFA steps and a synthetic test ticket. Do not give Google an employee's normal account or access to real customer tickets without organizational approval. A video or local demo alone may not satisfy the reviewer.

**Before submission, replace these access instructions:**

- Approved reviewer username / secure credential delivery: NEEDS OWNER.
- SSO/MFA and access expiry arrangement: NEEDS OWNER.
- Designated synthetic ticket URL and permitted test actions: NEEDS OWNER.

Fill in all three before submitting.

## Test the extension

1. Sign in with the approved reviewer account, open the designated synthetic ticket and open the toolbar popup. Toggle On/Off; choose a theme. Settings persist locally. Themes do not alter ticket content.
2. Observe the separate conversation/sidebar scrolling, newest-five disclosure, compact images and native-like Status control. A genuinely closed ticket shows disabled Closed and no helper Send/Save. Do not create a follow-up.
3. On the authorized synthetic ticket, switch reply modes with distinct sample drafts. Carry is optional; a different destination is protected. Field-only Save must retain a reply draft without sending it. Command/Ctrl+Enter is contextual; test sending only if that action is explicitly authorized for this synthetic ticket.
4. On a synthetic formatted email, confirm recognized quotes start open. Hide quoted email must show an excerpt; Show quoted email restores the original section. Unknown structures stay visible. Short banners remain inline; tall images have previews. Click Copy ticket once and paste a linked ticket number into a rich-text editor or a Markdown link into plain text. Copy does not update a ticket.
5. Open the toolbar popup on the synthetic ticket, confirm its number and click Export ticket. Close the popup; the download should still finish. Chrome downloads raw JSON; no hosted AI or publisher server is called. Optional Harvest styling can be tested if the test account has the native Harvest app: open Settings → Harvest and grant only the requested timer-origin access, inspect style changes, then turn it off. Do not start a timer.

6. With Helper on, use the native right-side toolbar to open and close Customer context, Knowledge, Related tickets and Apps as available. Confirm the toolbar stays visible when the panels are closed.
7. For viewer avatars, keep the synthetic ticket open in the Zendesk workspace and go to **Agent Home → Following**. The test account must already follow the synthetic ticket. If a second approved test agent is available, ask them to open that same ticket. Hover or use **Tab** on the avatar below the title to see the viewer’s name and activity. Ask the second agent to close the ticket and confirm their avatar disappears. Viewing is enough for this test.

Queue refresh uses Zendesk’s native view action and pauses during interaction.

## Separate local-AI utility

The store ZIP does not include or execute the Python utility. The source/developer release provides Start Local Review.command, a loopback browser reviewer and `scripts/process_ticket.py`. This separate tool needs installed Ollama models and produces review drafts only. The extension's main workspace features do not depend on it.
