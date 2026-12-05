# Chrome Web Store upload design

T90 covers an upload-only pilot for a future release. **Prepare Chrome Web Store draft** uses the checked ZIP from the tagged build and uploads it to the existing item. Forest verifies the version and clicks **Submit for review** in the dashboard. The v0.7.15 submission is outside the pilot.

## Start an upload

1. In **Actions → Prepare Chrome Web Store draft → Run workflow**, choose `main` and `upload-draft`. Use the exact release tag and the version shown as published. Set the confirmation checkbox after Forest authorizes this release and confirms the dashboard has no draft to preserve and no submission in progress.
2. Before approving the environment job, recheck the draft and review state. Coordinate dashboard edits and uploads until the job finishes. If the state is uncertain, stop.
3. Read the run summary. Confirm the exact draft and **Submit for review** in the dashboard. For an uncertain outcome, check the dashboard before starting a fresh run. GitHub's **Re-run jobs** keeps the old confirmation and is blocked for uploads.

The [prepare-store-release skill](../../.agents/skills/prepare-store-release/SKILL.md) can dispatch the configured workflow after authorization or hand off the checked ZIP for manual upload.

## Use the checked package

- Resolve `vX.Y.Z` to its commit and find the successful **Prepare tagged release** tag-push run in this repository for that tag and SHA. Stop on missing or ambiguous provenance. Download `extension-release` by workflow run ID. The artifact expires after 14 days. Use the matching verified GitHub release asset for a manual upload if the artifact has expired. [Tagged releases](TAGGED_RELEASES.md) · [Artifact download](https://github.com/actions/download-artifact)
- Verify the exact Store ZIP filename, its matching SHA-256 sidecar, and the root manifest’s version. Use publisher and item IDs from trusted repository configuration. Restrict the credentialed job to reviewed workflow code, treat the tag and artifact as data, and pin third-party actions to commit SHAs.
- Serialize uploads for this item without canceling an in-flight run. Check status immediately before sending the ZIP. Verify the response identifies the configured item and publisher, the expected published revision is present, and the requested version is newer than the published versions. Stop on any submitted revision during the pilot, an in-progress upload, a warning or takedown, or unknown or inconsistent status. [Store item IDs](../../CHROMEWEBSTORE.md#dashboard-draft-november-11-2026) · [Status fields](https://developer.chrome.com/docs/webstore/api/reference/rest/v2/publishers.items/fetchStatus)

## Configure the pilot

1. After Forest authorizes publisher and CI access, check for an existing service account in the Store dashboard's **Account** section. Google permits one per publisher. Enable the Chrome Web Store API in the Google Cloud project and use a publisher-linked account. [Publisher link](https://developer.chrome.com/docs/webstore/service-accounts) · [Enable the API](https://developer.chrome.com/docs/webstore/using-api)
2. Configure a dedicated Google Workload Identity Federation provider for GitHub OIDC. Restrict the provider to this repository's numeric owner and repository IDs, `refs/heads/main`, `workflow_dispatch`, the `chrome-web-store` environment, and `forest-jit/zendesk-helper/.github/workflows/store-upload.yml@refs/heads/main` in the `workflow_ref` claim. Grant the matched workload `roles/iam.workloadIdentityUser` on the publisher-linked account. [Google federation setup](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines) · [GitHub OIDC claims](https://docs.github.com/en/actions/reference/security/oidc)
3. Create the GitHub environment `chrome-web-store`. Limit deployments to the `main` branch and set Forest as the required reviewer. If Forest dispatches and approves the pilot, leave **Prevent self-review** off. Set environment variables `CWS_WORKLOAD_IDENTITY_PROVIDER` to the full provider resource name and `CWS_SERVICE_ACCOUNT` to the linked service account email. The job uses a short-lived OAuth access token with the `https://www.googleapis.com/auth/chromewebstore` scope. [GitHub environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments) · [Access token scopes](https://github.com/google-github-actions/auth#inputs-generating-oauth-20-access-tokens)
4. After workflow review and merge, run **Prepare Chrome Web Store draft** on `main` with the default `check-access` operation. It issues a read-only `fetchStatus` for the configured item using the actual upload-scoped token. After that passes, coordinate one approved future version for the live pilot.

The upload scope also authorizes the publish method. The client exposes only `fetchStatus` and `media.upload`. Use manual upload if the pilot is unavailable. [Publish scope](https://developer.chrome.com/docs/webstore/api/reference/rest/v2/publishers.items/publish)

## Interpret the upload result

1. Send the checked ZIP once to the v2 media upload endpoint. Require the correct item and `crxVersion` on a synchronous success before reporting the package accepted. [Upload method](https://developer.chrome.com/docs/webstore/api/reference/rest/v2/media/upload)
2. For `IN_PROGRESS`, poll status with bounded backoff. After a timeout, dropped connection, or uncertain response, inspect status without resending the ZIP. The async status is item-wide, covers the last 24 hours, and has no draft version or upload ID. An old success, `NOT_FOUND`, or an absent field cannot settle what happened to the request. Require dashboard confirmation before any retry after an ambiguous result. [Upload states](https://developer.chrome.com/docs/webstore/api/reference/rest/v2/UploadState) · [Status fields](https://developer.chrome.com/docs/webstore/api/reference/rest/v2/publishers.items/fetchStatus)
3. Report tag, commit, version, checksum, attempt outcome, and the dashboard link. Say when the draft version needs confirmation. Reserve **Ready for review** for a dashboard check that shows the exact draft version and an available **Submit for review** button. [Developer Dashboard](https://chrome.google.com/webstore/devconsole/5b7649a9-a4f0-44ce-acc9-f9f0d4d8d6ff/bbhdbfdfidlfihbbohohdndpppibgogf/edit/status)

The API can check submitted and published revisions. It cannot prove that an unsubmitted dashboard draft is absent. A release trigger or bot can replace manual dispatch only after there is a reliable way to account for outstanding drafts, timeouts, and manual dashboard uploads. Keep the preflight dashboard check in the pilot.

## Listing copy

Forest chose a standing description. The next authorized update replaces the version-specific copy in **Store listing → Description**. Keep per-version notes in GitHub. The v2 API has no listing-edit method, so update the description in the dashboard when the feature or disclosure copy changes. [API methods](https://developer.chrome.com/docs/webstore/api/reference/rest) · [Standing description](../../CHROMEWEBSTORE.md#detailed-description)

## Pilot acceptance

- First exercise mocked requests for synchronous success, asynchronous success, rejection, timeout, stale async status, and reruns. Assert zero upload calls for bad provenance, bad checksum/version, a different item, active review, or an ambiguous draft. Assert one upload at most for an uncertain attempt and no calls to submit, cancel, or publish.
- With Forest’s approval, run the read-only credential check and then upload one explicitly approved future tag. Verify the dashboard shows the exact version as a draft with **Submit for review** available. Forest submits it. Keep the existing fresh Store-install check after publication. [Store update procedure](https://developer.chrome.com/docs/webstore/update)
