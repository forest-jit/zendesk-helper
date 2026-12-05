---
name: prepare-store-release
description: Prepare an exact tagged Jones IT Zendesk Helper release for Chrome Web Store review. Use for requests to stage a Store draft, verify a tagged Store ZIP, or hand a release to Forest for submission.
---

# Prepare a Store release

Use this skill from the Zendesk Helper checkout. Read [the release workflow](../../../docs/WORKFLOW.md), [the Store readiness record](../../../CHROMEWEBSTORE.md), and T90 in [the task queue](../../../TASKS.md). The readiness record identifies the existing dashboard item and holds the standing description.

1. Establish the exact `vX.Y.Z` tag from the request. Use the project's GitHub repository and the successful **Prepare tagged release** run. Run `python3 -B scripts/prepare_store_release.py vX.Y.Z --output-dir /absolute/path/to/new-directory` from the checkout. The command downloads the checked artifact and reports the ZIP path, commit, checksum, and run URL. It creates the output directory on success. If the artifact expired, use the matching verified GitHub release asset as described in [Tagged releases](../../../docs/release/TAGGED_RELEASES.md). Stop on a provenance or checksum mismatch.
2. Check T90 and [the upload setup](../../../docs/release/STORE_UPLOAD_DESIGN.md#configure-the-pilot). Until access is verified, hand Forest the checked ZIP and dashboard link for manual upload. With access verified, use **Prepare Chrome Web Store draft** on reviewed `main` with `operation=upload-draft`, the authorized `tag`, the dashboard's `published_version` and `dashboard_clear=true` only after Forest confirms the item is clear. Wait for the exact dispatched run. If waiting for environment approval, tell Forest to recheck the dashboard before approving. An uncertain result requires inspection before a fresh dispatch.
3. On the first approved release that adopts the standing description, use **Store listing → Description** and **Save draft**. For subsequent releases, edit the description only when the feature or disclosure copy changes. Old release artifacts may include a version section. Use the **Detailed description** in the readiness record as the source for standing copy.
4. Report the version and checksum, link the tagged run and dashboard, and say whether the ZIP was verified or the exact dashboard draft was confirmed. Forest owns **Submit for review** and its confirmation. A package verification or upload result alone does not establish dashboard readiness.
