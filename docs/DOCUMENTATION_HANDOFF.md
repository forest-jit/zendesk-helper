# Turn an export into reviewed notes

**Open Start Local Review.command**, choose a ticket JSON file, then click **Create summary**. The local app writes a short knowledge-base draft for you to review before adding it to Notion.

The local reviewer comes with the development ZIP.

## 1. Export the ticket

1. Open the ticket in Zendesk.
2. Open the helper from the toolbar. Check **Current ticket: #…**.
3. Click **Export ticket**. Chrome downloads raw ticket JSON. The helper requests a `ticket-….raw.json` name; some browser profiles may rename it to `download.json` or a numbered copy. Use the newest download from that action.

Export does not save fields or send a draft. Once requested, it can finish after the popup closes. On a page that is not a ticket, the button is disabled. The Settings tab chooser is only for temporary theme previews and the manual title tool.

**Solved → Close and export** remains available when resolving a ticket. It records Zendesk’s **Solved** status, then downloads after the save is acknowledged; it does not set irreversible Closed.

Exports contain original ticket information, all rendered comments including hidden history/quotes, and accessible image data. They do not fetch history Zendesk has not loaded. Missing media is reported.

## 2. Open the local reviewer

1. In the project folder, double-click **Start Local Review.command**. Keep its terminal window open.
2. The review page opens in your usual browser.
3. Choose the raw JSON file. Leave **Read included images too** checked when images matter.
4. Click **Create summary** when local models are ready. If Ollama is stopped or a summary fails, click **Review evidence manually**.

If Ollama or a required model is missing, open **Setup guide** in the reviewer for installation steps.

Closing the browser tab does not cancel processing. Refreshing the same tab reconnects to its job during that browser session. Restarting the local server loses its in-memory job list; completed files remain on disk.

The reviewer listens on `127.0.0.1` only and talks to downloaded Ollama models. It keeps the chosen raw input in memory rather than saving a second raw copy. Results are saved under:

```text
~/Library/Application Support/Jones IT Zendesk Helper/Reviews/
```

Each review has its own folder containing `notion-draft.md` and `processed.json`. Downloads create another copy where your browser normally saves files. Stop the local server with Control–C when finished.

### Review evidence manually

1. Open **Find supporting excerpts** to search the redacted messages. For a documented fix, copy an exact excerpt for the recorded action and another for the reported result. Both can come from the same message. Choose **Unresolved** for an open check, a limited workaround or an unclear outcome.
2. If screenshots matter, check the originals through the Zendesk ticket link. Apple Vision can show unverified text from embedded images on a Mac with configured Swift tools. After setup, it spends up to 20 seconds reading images per review. Open **Media not analyzed** for anything it could not read or reach in time.
3. Click **Save review record** to keep evidence and notes locally without making a Notion draft. To export a draft, write a title and up to 120 words, select supporting evidence, and click **Preview draft**. Check that the wording follows from the evidence. Click **Confirm fix draft** or **Confirm unresolved draft** to enable copy and download. Changes require a fresh preview and confirmation.
4. Use **Cancel manual review** while evidence is being prepared. **Back to automatic** leaves the file selected and closes the editor. Past saves stay in their review folders. A page refresh can reconnect to prepared evidence, but clears unsaved editor text.

A manual review can save `review-record.json` and `notion-draft.md` independently. The app never saves a second copy of the raw export.

## 3. Check the result

1. Read the **Notion draft** and check the linked Zendesk ticket. If the export has no usable ticket source, the review explains why and the draft omits the link.
2. Open **Review evidence** to see supporting excerpts, recorded actions, reported results and open questions. Expand **Check cited messages** to compare the excerpt with the redacted message. **C3** means the third exported message.
3. Check **Image observations to verify** against the originals. Look for gaps under **Media not analyzed**. The vision model has previously confused Pending with Active. Raw image pixels reach the local model before text redaction.

The reviewer checks excerpts against the redacted messages and corrects a shifted reference only when one message matches. Check that the excerpt supports the advice. A reported fix needs a recorded action and result. Review any pending work under **Check during review**.

If review stops because the model claimed a fix without enough evidence, check the ticket for a recorded action and reported result. Click **Create summary** to try again.

Known identities and common contact patterns are scrubbed before and after text inference. This can miss names, identifiers and context clues. Neither the app nor its output is an anonymization guarantee.

## 4. Add only the reviewed draft to Notion

Choose **Download Notion draft** or **Copy Markdown**. If the browser blocks copying, use the download button next to the error. Check for an existing article, then paste or import the Markdown into your intended page. Edit the advice and remove any remaining personal information before sharing. Verify that the linked Zendesk ticket ID opens the right ticket. In Notion Desktop, open the downloaded Markdown file. In the preview, choose **Import to Notion**, select **Private Page**, and click **Continue**. A synthetic import kept the heading, body, and Zendesk link.

A fictional example:

> **Microsoft apps inaccessible after an email change**
>
> If someone loses access to Microsoft apps after changing their email address, check whether their license is still assigned to the old account in the Microsoft 365 admin center.

The draft ends with a **Source** line linking the Zendesk ticket ID when the export has a valid source. The review keeps the supporting excerpts and open questions available separately.

A useful request for Notion AI after review:

> Compare this reviewed draft with our existing documentation. Suggest an existing article to update, identify duplicates, and propose the changes. Keep uncertainty and do not invent missing steps. Show the proposal before changing pages.

Review screenshots separately before sharing them. Keep raw exports and unreviewed images out of hosted AI tools and public repositories.

## First-time model setup on another Mac

Install [Ollama](https://ollama.com/download) from its official site, start it, then download these local models:

```sh
ollama pull mistral
ollama pull qwen2.5vl:3b
python3 scripts/process_ticket.py --check
```

Both models are already installed on the maintainer’s M4 Pro Mac. The processor checks for local downloaded models and refuses cloud models. It unloads the vision model before text synthesis to reduce shared-memory pressure. Large tickets are read in chunks, then combined into one structured review.

Ollama must listen on `127.0.0.1:11434`; the reviewer does not expose it to your network. API behavior: [structured outputs](https://docs.ollama.com/capabilities/structured-outputs) and [local generation](https://docs.ollama.com/api/generate).

## Command-line options

For a specific output folder:

```sh
python3 scripts/process_ticket.py "/absolute/path/to/ticket.raw.json" \
  --output "/absolute/path/to/review-folder"
```

Use `--text-only` to skip images. For inaccessible images, place local copies named `image-001.png`, etc. in a folder and pass `--media-dir "/absolute/path/to/images"`. `--fetch-public-media` explicitly opts into public HTTPS downloads without browser cookies; private authenticated attachments may remain unavailable.

If review finds another identifying term, rerun with `--redact-term "Term to remove"`; repeat as needed. Raw inputs stay unchanged. Review the new output again before sharing.

## Synthetic draft checks

Use [the fictional fixture set](../tests/fixtures/local-review-eval.json) for the draft regression and later model comparisons. Each case includes a raw `ticket`, a `modelResponse` for offline tests and `expected` draft wording, source URL, resolution status and claims to omit. Compare actual model wording against the facts in `expected.body`. The offline test uses exact text to catch rendering changes.

`processed.json` schema 3 stores the shareable `draft` as `title`, `body`, `source` and `sourceIssue`. The source includes `ticketId` and a canonical agent ticket URL on the configured tenant. The reviewer retains the `markdown` and `summary` fields for downloads and keeps `draftNote` and its excerpt in `summary`. Older raw exports still work, and the review screen can display the saved Markdown from earlier review results.
