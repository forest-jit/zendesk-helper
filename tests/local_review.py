"""Offline reviewer checks: local request boundaries, job lifetime and useful output shape."""

import json
import socket
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import local_review
import process_ticket

FIXTURES = Path(__file__).with_name("fixtures") / "local-review-eval.json"


def sample_summary():
    return {
        "title": "A connection problem",
        "draftNote": {
            "text": "A restart did not restore the connection.",
            "sources": ["C1"],
            "evidence": "A restart did not help.",
        },
        "summary": "A connection failed.",
        "conclusion": "No successful fix is recorded.",
        "resolutionStatus": "not_recorded",
        "actions": [
            {
                "text": "A restart did not help.",
                "sources": ["C1"],
                "evidence": "A restart did not help.",
            }
        ],
        "verification": [],
        "conclusionSources": [],
        "openQuestions": ["Was the certificate checked?"],
    }


class SummaryChecks(unittest.TestCase):
    def test_chunks_keep_message_references_and_all_text(self):
        ticket = {
            "comments": [
                {"body": "A" * 350, "visibility": "public"},
                {"body": "B" * 150, "visibility": "internal"},
            ]
        }
        chunks, refs = process_ticket.evidence_chunks(ticket, str, limit=250)
        self.assertEqual([r["id"] for r in refs], ["C1", "C2"])
        self.assertIn("continued", "".join(chunks))
        self.assertEqual("".join(chunks).count("A"), 350)
        self.assertEqual("".join(chunks).count("B"), 150)

    def test_invented_references_are_rejected(self):
        summary = sample_summary()
        summary["actions"][0]["sources"] = ["C99"]
        with self.assertRaises(ValueError):
            process_ticket.validate_summary(
                summary, [{"id": "C1", "text": "A restart did not help."}], str
            )

    def test_existing_reference_with_wrong_excerpt_is_rejected(self):
        summary = sample_summary()
        with self.assertRaises(ValueError):
            process_ticket.validate_summary(
                summary,
                [{"id": "C1", "text": "The requester asked for a different thing."}],
                str,
            )

    def test_shifted_reference_is_corrected_only_by_unique_original_excerpt(self):
        summary = sample_summary()
        summary["actions"][0]["evidence"] = "[C1] A restart did not help."
        refs = [
            {"id": "C1", "text": "An unrelated request."},
            {"id": "C2", "text": "A restart did not help."},
        ]
        checked = process_ticket.validate_summary(summary, refs, str)
        self.assertEqual(checked["actions"][0]["sources"], ["C2"])
        self.assertTrue(checked["actions"][0]["referenceCorrectedByExcerpt"])
        self.assertEqual(checked["draftNote"]["sources"], ["C2"])
        self.assertTrue(checked["draftNote"]["referenceCorrectedByExcerpt"])

    def test_draft_guidance_needs_a_literal_excerpt(self):
        summary = sample_summary()
        summary["draftNote"]["evidence"] = "The connection was restored."
        with self.assertRaisesRegex(ValueError, "excerpt does not match"):
            process_ticket.validate_summary(
                summary, [{"id": "C1", "text": "A restart did not help."}], str
            )

    def test_future_followup_is_not_presented_as_verification(self):
        summary = sample_summary()
        summary["verification"] = [
            {
                "text": "The requester confirmed access.",
                "sources": ["C1"],
                "evidence": "The requester will follow up tomorrow.",
            }
        ]
        summary["resolutionStatus"] = "partial"
        summary["conclusionSources"] = ["C1"]
        refs = [
            {
                "id": "C1",
                "text": "A restart did not help. The requester will follow up tomorrow.",
            }
        ]
        checked = process_ticket.validate_summary(summary, refs, str)
        self.assertEqual(checked["verification"], [])
        self.assertIn("pending work", checked["reviewNotes"][0])
        self.assertEqual(checked["resolutionStatus"], "partial")
        draft = process_ticket.build_draft(checked, {})
        self.assertNotIn("confirmed access", draft["body"])

    def test_a_reported_result_without_a_recorded_action_is_not_a_fix(self):
        summary = sample_summary()
        summary["resolutionStatus"] = "documented"
        summary["actions"] = []
        summary["verification"] = [
            {
                "text": "Access was restored after reconnecting.",
                "sources": ["C2"],
                "evidence": "The connection works again.",
            }
        ]
        summary["conclusionSources"] = ["C2"]
        with self.assertRaisesRegex(ValueError, "model claimed a fix"):
            process_ticket.validate_summary(
                summary,
                [
                    {"id": "C1", "text": "A restart did not help."},
                    {"id": "C2", "text": "The connection works again."},
                ],
                str,
            )

    def test_closure_for_no_reply_cannot_verify_a_fix(self):
        closure = "Closing the ticket after no reply from the requester."
        summary = sample_summary()
        summary["resolutionStatus"] = "documented"
        summary["conclusionSources"] = ["C2"]
        summary["verification"] = [
            {"text": "Access was restored.", "sources": ["C2"], "evidence": closure}
        ]
        with self.assertRaisesRegex(ValueError, "model claimed a fix"):
            process_ticket.validate_summary(
                summary,
                [
                    {"id": "C1", "text": "A restart did not help."},
                    {"id": "C2", "text": closure},
                ],
                str,
            )

    def test_draft_rendering_keeps_prose_plain_and_removes_citations(self):
        summary = sample_summary()
        summary["draftNote"]["text"] = "Check *one* setting. [C1] (C2, C3)\n# Follow up."
        summary = process_ticket.validate_summary(
            summary, [{"id": "C1", "text": "A restart did not help."}], str
        )
        draft = process_ticket.build_draft(summary, {})
        self.assertEqual(draft["body"], "Check *one* setting. # Follow up.")
        self.assertEqual(
            process_ticket.review_markdown(draft),
            "# A connection problem\n\nCheck \\*one\\* setting. \\# Follow up.\n",
        )

    def test_draft_word_limit_keeps_long_procedures_intact_or_asks_for_retry(self):
        summary = sample_summary()
        summary["draftNote"]["text"] = "word " * 120
        self.assertEqual(len(process_ticket.build_draft(summary, {})["body"].split()), 120)
        summary["draftNote"]["text"] += "limit"
        with self.assertRaisesRegex(ValueError, "exceeded 120 words"):
            process_ticket.build_draft(summary, {})

    def test_synthetic_cases_render_a_short_note_with_separate_evidence(self):
        for case in json.loads(FIXTURES.read_text())["cases"]:
            with self.subTest(case=case["id"]), tempfile.TemporaryDirectory() as folder:
                expected = case["expected"]
                out = Path(folder)
                with patch.object(process_ticket, "check_models"), patch.object(
                    process_ticket, "generate", return_value=json.dumps(case["modelResponse"])
                ):
                    result = process_ticket.process(
                        case["ticket"], out, "mistral:latest", "qwen2.5vl:3b"
                    )
                draft = result["draft"]
                markdown = (out / "notion-draft.md").read_text()
                self.assertEqual(result["schemaVersion"], 3)
                self.assertEqual(json.loads((out / "processed.json").read_text()), result)
                self.assertEqual(result["summary"]["resolutionStatus"], expected["resolutionStatus"])
                self.assertEqual(draft["body"], expected["body"])
                self.assertEqual(draft["title"], expected["title"])
                self.assertEqual(result["markdown"], markdown)
                lines = ["# " + expected["title"], "", expected["body"]]
                if expected["source"]:
                    self.assertIsNone(draft["sourceIssue"])
                    self.assertEqual(draft["source"]["url"], expected["source"])
                    label = expected["source"].rsplit("/", 1)[1]
                    lines += ["", f"Source: [Zendesk #{label}]({expected['source']})"]
                else:
                    self.assertIsNone(draft["source"])
                    self.assertTrue(draft["sourceIssue"])
                self.assertEqual(markdown, "\n".join(lines) + "\n")
                for unwanted in expected["mustOmit"]:
                    self.assertNotIn(unwanted.casefold(), markdown.casefold())
                self.assertTrue(result["summary"]["draftNote"]["evidence"])
                self.assertTrue(result["sourceReferences"])
                self.assertEqual(len(result["missingMedia"]), len(case["ticket"].get("media", [])))
                self.assertNotIn("prairie@example.test", json.dumps(result))


class NativeInputChecks(unittest.TestCase):
    def test_slow_native_start_reads_the_complete_input(self):
        data = b"x" * 131072
        result = local_review.run_local(
            [sys.executable, "-c",
             "import sys, time; time.sleep(0.3); sys.stdout.buffer.write(sys.stdin.buffer.read())"],
            threading.Event(), 3, data,
        )
        self.assertEqual(result, data)


class LauncherChecks(unittest.TestCase):
    def test_occupied_port_falls_back_to_an_available_loopback_port(self):
        with tempfile.TemporaryDirectory() as folder, socket.socket() as occupied:
            occupied.bind(("127.0.0.1", 0))
            occupied.listen()
            port = occupied.getsockname()[1]
            output = Path(folder) / "Reviews"
            argv = ["local_review.py", "--port", str(port), "--open"]
            with patch.object(local_review, "default_output", return_value=output):
                with patch.object(sys, "argv", argv):
                    with patch.object(
                        local_review.ReviewServer, "serve_forever", autospec=True
                    ) as serve, patch.object(local_review.webbrowser, "open") as open_page:
                        local_review.main()
            serve.assert_called_once()
            server = serve.call_args.args[0]
            self.assertEqual(server.server_address[0], "127.0.0.1")
            self.assertNotEqual(server.server_port, port)
            self.assertGreater(server.server_port, 0)
            open_page.assert_called_once_with(server.origin)
            self.assertFalse((Path(folder) / ".review-server.json").exists())


class LocalServerChecks(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.release = threading.Event()

        def fake_processor(ticket, folder, *_args, progress=None, **_kwargs):
            progress("Reading messages")
            self.release.wait(3)
            result = {"summary": sample_summary(), "markdown": "A reviewed draft"}
            (folder / "notion-draft.md").write_text(result["markdown"])
            (folder / "processed.json").write_text(json.dumps(result))
            return result

        self.server = local_review.ReviewServer(
            ("127.0.0.1", 0), Path(self.folder.name), fake_processor
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.release.set()
        self.server.shutdown()
        self.server.server_close()
        self.folder.cleanup()

    def request(self, path, data=None, headers=None, token=True):
        own_headers = {"Origin": self.server.origin}
        if token:
            own_headers["X-Review-Token"] = self.server.token
        own_headers.update(headers or {})
        body = json.dumps(data).encode() if data is not None else None
        return urllib.request.urlopen(
            urllib.request.Request(
                self.server.origin + path, data=body, headers=own_headers
            ),
            timeout=3,
        )

    def test_foreign_origin_host_and_missing_token_are_rejected(self):
        for headers, token in [
            ({"Origin": "https://outside.example"}, True),
            ({"Host": "outside.example"}, True),
            ({}, False),
        ]:
            with self.assertRaises(urllib.error.HTTPError) as error:
                self.request(
                    "/api/jobs",
                    {"ticket": {"comments": [{"body": "Test"}]}},
                    headers,
                    token,
                )
            self.assertEqual(error.exception.code, 403)

    def test_one_local_job_continues_without_a_browser_connection(self):
        response = json.load(
            self.request(
                "/api/jobs",
                {"ticket": {"comments": [{"body": "Test"}]}, "readImages": False},
            )
        )
        key = response["id"]
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.request("/api/jobs", {"ticket": {"comments": [{"body": "Another"}]}})
        self.assertEqual(error.exception.code, 409)
        self.release.set()
        job = self.wait_for_review(key)
        self.assertEqual(job["state"], "ready")
        self.assertEqual(
            self.request("/api/jobs/" + key + "/notion-draft.md").read(),
            b"A reviewed draft",
        )
        with self.assertRaises(urllib.error.HTTPError):
            self.request("/api/jobs/" + key + "/other-file")
        self.assertNotIn("ticket", job)

    def wait_for_review(self, key):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            job = json.load(self.request("/api/jobs/" + key))
            if job["state"] != "running":
                return job
            time.sleep(0.01)
        self.fail("The review did not finish.")

    def test_manual_retention_preserves_automatic_results_and_downloads(self):
        self.release.set()
        ticket = {"comments": [{"body": "A test message for the review."}]}

        def start(mode=None):
            data = {"ticket": ticket, "readImages": False}
            if mode:
                data["mode"] = mode
            key = json.load(self.request("/api/jobs", data))["id"]
            return key, self.wait_for_review(key)

        original, job = start()
        self.assertEqual(job["state"], "ready")

        manual_keys = []
        for _ in range(7):
            key, job = start("manual")
            self.assertEqual(job["state"], "prepared")
            manual_keys.append(key)
        self.assertEqual(start()[1]["state"], "ready")

        original_path = "/api/jobs/" + original
        self.assertEqual(json.load(self.request(original_path))["state"], "ready")
        with self.request(original_path + "/notion-draft.md") as response:
            self.assertEqual(response.read(), b"A reviewed draft")
        with self.request(original_path + "/processed.json") as response:
            self.assertEqual(json.load(response)["markdown"], "A reviewed draft")

        with self.assertRaises(urllib.error.HTTPError) as error:
            self.request("/api/jobs/" + manual_keys[0])
        self.assertEqual(error.exception.code, 404)
        for key in manual_keys[1:]:
            with self.request("/api/jobs/" + key) as response:
                self.assertEqual(json.load(response)["state"], "prepared")

    def test_assisted_record_preview_and_confirm_are_separate(self):
        sentence = "Cleared the stale reservation. The final DHCP lease renewed successfully."
        ticket = {
            "ticketId": "920018", "title": "DHCP",
            "comments": [{"body": sentence}],
        }
        self.server.processor = lambda *_args, **_kw: self.fail("Ollama path called")
        key = json.load(self.request("/api/jobs", {
            "mode": "manual", "ticket": ticket, "readImages": False,
        }))["id"]
        job = self.wait_for_review(key)
        self.assertEqual(job["state"], "prepared")
        self.assertEqual(job["evidence"]["sourceReferences"][0]["text"], sentence)
        folder = Path(self.folder.name) / key
        self.assertFalse(folder.exists())
        path = "/api/jobs/" + key
        content = {"state": "documented", "title": "DHCP lease renewal",
                   "body": "Cleared the stale reservation. The final DHCP lease renewed successfully.",
                   "action": {"id": "C1", "excerpt": "Cleared the stale reservation."},
                   "outcome": {"id": "C1", "excerpt": "The final DHCP lease renewed successfully."}}
        with self.request(path + "/record", content) as response:
            self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertTrue((folder / "review-record.json").is_file())
        preview = json.load(self.request(path + "/preview", content))
        self.assertNotIn("markdown", preview)
        self.assertFalse((folder / "notion-draft.md").exists())
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.request(path + "/notion-draft.md")
        self.assertEqual(error.exception.code, 404)
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.request(path + "/confirm", {**content, "body": "Edited", "preview": preview["preview"]})
        self.assertEqual(error.exception.code, 409)
        self.assertFalse((folder / "notion-draft.md").exists())
        preview = json.load(self.request(path + "/preview", content))
        body = {**content, "preview": preview["preview"]}
        confirmed = json.load(self.request(path + "/confirm", body))
        self.assertEqual(confirmed["markdown"], (folder / "notion-draft.md").read_text())
        self.assertIn("[Zendesk #920018](https://itjones.zendesk.com/agent/tickets/920018)", confirmed["markdown"])
        self.assertEqual(json.load(self.request(path + "/confirm", body)), confirmed)

    def test_assisted_unavailable_media_and_bad_source_stay_reviewable(self):
        ticket = {
            "ticketId": "8", "sourceUrl": "https://itjones.zendesk.com/agent/tickets/9",
            "comments": [{"body": "Contact prairie@example.test. No DHCP lease was offered."}],
            "media": [{"dataUrl": "data:image/png;base64,AAAA"}],
        }
        with patch.object(self.server, "ocr_binary", return_value=None):
            key = json.load(self.request("/api/jobs", {"mode": "manual", "ticket": ticket}))["id"]
            job = self.wait_for_review(key)
        evidence = job["evidence"]
        self.assertIsNone(evidence["source"])
        self.assertIn("different tickets", evidence["sourceIssue"])
        self.assertNotIn("prairie@example.test", json.dumps(evidence))
        self.assertIn("Apple Vision OCR unavailable", evidence["missingMedia"][0]["reason"])
        path = "/api/jobs/" + key
        content = {"state": "unresolved", "title": "DHCP lease", "body": "No DHCP lease was offered.",
                   "support": {"id": "C1", "excerpt": "No DHCP lease was offered."}}
        for suffix, body in [
            ("/preview", {**content, "support": {"id": "C1", "excerpt": "An invented exact quotation."}}),
            ("/record", {**content, "state": "documented", "action": content["support"]}),
        ]:
            with self.assertRaises(urllib.error.HTTPError) as error:
                self.request(path + suffix, body)
            self.assertEqual(error.exception.code, 400)
        preview = json.load(self.request(path + "/preview", content))
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.request(path + "/confirm", {**content, "preview": preview["preview"]}, token=False)
        self.assertEqual(error.exception.code, 403)
        self.request(path + "/record", content).close()
        self.assertFalse((Path(self.folder.name) / key / "notion-draft.md").exists())
        self.request(path + "/cancel", {}).close()
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.request(path + "/confirm", {**content, "preview": preview["preview"]})
        self.assertEqual(error.exception.code, 404)

    def test_assisted_ocr_processes_more_than_three_images_within_its_budget(self):
        ticket = {
            "comments": [{"body": "No DHCP lease was offered."}],
            "media": [{"dataUrl": "data:image/png;base64,AAAA"} for _ in range(5)],
        }
        with (
            patch.object(self.server, "ocr_binary", return_value=Path("/fake/read-image")),
            patch.object(local_review, "run_local", return_value=b"DHCP lease not offered") as ocr,
        ):
            key = json.load(self.request("/api/jobs", {"mode": "manual", "ticket": ticket}))["id"]
            evidence = self.wait_for_review(key)["evidence"]
            self.assertEqual(evidence["imagesAnalyzed"], 5)
            self.assertEqual(ocr.call_count, 5)
            self.assertEqual(evidence["missingMedia"], [])

            with patch.object(local_review, "OCR_BUDGET_SECONDS", 0):
                key = json.load(self.request("/api/jobs", {"mode": "manual", "ticket": ticket}))["id"]
                evidence = self.wait_for_review(key)["evidence"]
            self.assertEqual(ocr.call_count, 5)
            self.assertEqual(evidence["imagesSkippedByChoice"], 0)
            self.assertEqual(len(evidence["missingMedia"]), 5)
            self.assertTrue(all("time limit" in image["reason"] for image in evidence["missingMedia"]))

    def test_assisted_cancel_releases_preparation_and_allows_retry(self):
        ticket = {"comments": [{"body": "No DHCP lease was offered."}],
                  "media": [{"dataUrl": "data:image/png;base64,AAAA"}]}
        started = threading.Event()

        def wait_for_cancel(cancel):
            started.set()
            if not cancel.wait(2):
                raise AssertionError("Cancellation was not propagated")
            raise local_review.ReviewCanceled

        with patch.object(self.server, "ocr_binary", side_effect=wait_for_cancel):
            key = json.load(self.request("/api/jobs", {"mode": "manual", "ticket": ticket}))["id"]
            self.assertTrue(started.wait(1))
            self.request("/api/jobs/" + key + "/cancel", {}).close()
            limit = time.monotonic() + 2
            while time.monotonic() < limit:
                job = json.load(self.request("/api/jobs/" + key))
                if job["state"] == "canceled":
                    break
                time.sleep(0.01)
            self.assertEqual(job["state"], "canceled")
        self.assertFalse((Path(self.folder.name) / key).exists())
        retry = json.load(self.request("/api/jobs", {
            "mode": "manual", "ticket": ticket, "readImages": False,
        }))["id"]
        self.assertEqual(self.wait_for_review(retry)["state"], "prepared")

    def test_assisted_failed_save_can_retry_the_same_confirmation(self):
        ticket = {"comments": [{"body": "No DHCP lease was offered."}]}
        key = json.load(self.request("/api/jobs", {"mode": "manual", "ticket": ticket}))["id"]
        self.assertEqual(self.wait_for_review(key)["state"], "prepared")
        path = "/api/jobs/" + key
        content = {"state": "unresolved", "title": "DHCP", "body": "No DHCP lease was offered.",
                   "support": {"id": "C1", "excerpt": "No DHCP lease was offered."}}
        preview = json.load(self.request(path + "/preview", content))
        payload = {**content, "preview": preview["preview"]}
        with patch.object(local_review, "write_private", side_effect=OSError):
            with self.assertRaises(urllib.error.HTTPError) as error:
                self.request(path + "/confirm", payload)
            self.assertEqual(error.exception.code, 500)
        self.assertFalse((Path(self.folder.name) / key).exists())
        result = json.load(self.request(path + "/confirm", payload))
        self.assertIn("No DHCP lease was offered.", result["markdown"])

    def test_contradictory_draft_is_never_exposed_for_copy_or_download(self):
        closure = "Ticket closed for inactivity because we received no response."
        model = sample_summary()
        model.update(
            title="Microsoft apps inaccessible",
            draftNote={
                "text": "Reassign the license to restore access. Access was restored.",
                "sources": ["C1"],
                "evidence": closure,
            },
            resolutionStatus="documented",
            actions=[],
            verification=[
                {"text": "Access was restored.", "sources": ["C1"], "evidence": closure}
            ],
            conclusionSources=["C1"],
        )
        self.server.processor = process_ticket.process
        with patch.object(process_ticket, "check_models"), patch.object(
            process_ticket, "generate", return_value=json.dumps(model)
        ):
            response = json.load(
                self.request("/api/jobs", {"ticket": {"comments": [{"body": closure}]}})
            )
            key = response["id"]
            job = self.wait_for_review(key)
        self.assertEqual(job["state"], "error")
        self.assertIn("recorded action and reported result", job["error"])
        self.assertIn("Create summary", job["error"])
        self.assertNotIn("result", job)
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.request("/api/jobs/" + key + "/notion-draft.md")
        self.assertEqual(error.exception.code, 404)
        self.assertEqual(list((Path(self.folder.name) / key).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
