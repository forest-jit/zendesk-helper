# Make a release from a version tag

A **tag** is a name attached to one exact Git commit. Pushing a tag such as `v0.7.12` asks GitHub to package that exact commit as version `0.7.12`.

The workflow creates a **draft GitHub release** with a Store ZIP, a development ZIP, checksums and release notes from CHANGELOG.md. It exports the standing description as `store-description.txt`. No Google credentials are needed for this stage.

The owner authorized preparation of v0.7.13. Store submission is an owner step.

## First release

Open the repository's [Actions](https://github.com/forest-jit/zendesk-helper/actions/workflows/release.yml). A successful **Prepare tagged release** run provides the files under **Artifacts** for 14 days. The same files are attached to a draft under [Releases](https://github.com/forest-jit/zendesk-helper/releases), where repository collaborators can review them without the artifact expiry.

Choose the ZIP ending in **store.zip** for your first Chrome Web Store upload. The development ZIP adds optional local-processing tools. The GitHub-generated “Source code” archives are the full repository; do not use them for the store.

A draft is visible to repository collaborators, not ordinary visitors. Clicking **Publish release** makes these downloads public because this repository is public. Publishing a GitHub release does not publish the Chrome extension to the store.

## Next release: five steps

1. **Update the version.** For example, set `manifest.json` to `0.7.12`, then run `npm version 0.7.12 --no-git-tag-version`. npm updates `package.json` and `package-lock.json`. Use the same three-number version everywhere.
2. **Test and document the change.** Run `npm run format:check` and `npm run check`; test changed behavior in Chrome. Update the guide, TASKS.md and CHROMEWEBSTORE.md as relevant. Add plain-language changes to CHANGELOG.md under Unreleased, then move them into a section such as `## 0.7.12 - 2026-11-13` before tagging. Missing or empty version notes stop the release. A green automated check is not live UI acceptance.
3. **Review and commit.** Use `git status` and `git diff`. Commit the intended source/version/documentation files. Keep customer data, exports and credentials out of Git.
4. **Push the commit and tag.** From this repository, with the example version:

   ```sh
   git push origin main
   git tag -a v0.7.12 -m "Jones IT Zendesk Helper 0.7.12"
   git push origin v0.7.12
   ```

5. **Open Actions, then Releases.** Wait for **Prepare tagged release** to pass. Review the draft notes and download the matching store ZIP. Existing Web Store owners can upload it to the same store item.

The workflow is `.github/workflows/release.yml`. Normal branch pushes run checks without making release files. The release build has read-only repository access; only the final draft job gets `contents: write` through GitHub's short-lived token. No personal token is stored in the workflow.

## If it fails

- **Version mismatch:** the tag and version files differ. Do not move an existing release tag to different code. Correct the version in a new commit and use a new version/tag.
- **Checks or packaging fail:** open the failed step. If code needs changing, make a new version/tag. Use **Re-run failed jobs** only for a transient failure with unchanged tagged source.
- **Draft already exists:** do not overwrite it automatically. Review its files and provenance; the workflow deliberately refuses to replace an existing release.
- **Cannot see a draft:** sign in with a repository collaborator account. Public visitors cannot see drafts.

## Connect the Chrome Web Store later

Use the [prepare-store-release skill](../../.agents/skills/prepare-store-release/SKILL.md) to fetch and verify the tagged ZIP. The [upload pilot](STORE_UPLOAD_DESIGN.md) uses that ZIP once publisher access is configured and verified. If the Actions artifact expired, use the Store ZIP and matching checksum from the GitHub draft for the tag. Confirm its provenance against the successful tagged run before uploading manually. Forest clicks **Submit for review**.

Chrome automatically distributes approved store updates on its own schedule, subject to organization policy. A local unpacked installation does not turn into the store installation or promise settings/draft migration.

References: [GitHub tag triggers](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onpushbranchestagsbranches-ignoretags-ignore), [draft creation](https://cli.github.com/manual/gh_release_create), [Chrome publishing API](https://developer.chrome.com/docs/webstore/using-api).

## Keep one changelog

CHANGELOG.md is the source for user-facing release notes. Keep each group to five bullets when practical. Say what the user will notice; avoid commit IDs, internal implementation details, vague “improvements” and unsupported claims. Put a fix under Fixed, a new capability under Added, and a change to existing behavior under Changed. Include known limits that affect use. Do not invent empty sections.

Every tag puts its matching changelog entry in the GitHub release notes. At the next authorized Store update, paste the standing `store-description.txt` into **Store listing → Description** and click **Save draft**. Edit it again when the feature or disclosure copy changes. Use the [Store readiness record](../../CHROMEWEBSTORE.md#detailed-description) for the standing copy if preparing a tag built before this change.

A normal source push runs checks. A version tag prepares a draft release. Publish that GitHub draft when the notes and assets are ready for users. Upload the Store ZIP to the existing item. Forest submits each new version for Google review.

The owner reported the first Chrome Web Store publication on November 12, 2026. Current listing: https://chromewebstore.google.com/detail/jones-it-zendesk-helper/bbhdbfdfidlfihbbohohdndpppibgogf. Do not treat a later GitHub release as confirmation of a later store approval.
