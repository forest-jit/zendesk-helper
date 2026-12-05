"""Offline reviewer checks: local request boundaries, job lifetime and useful output shape."""

import json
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
