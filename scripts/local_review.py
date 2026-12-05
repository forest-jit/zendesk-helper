#!/usr/bin/env python3
"""Run automatic and manual reviews of ticket exports over loopback.

The browser sends a chosen JSON file to this process. Raw input stays in memory;
review files go to a private local folder. Nothing is published to Notion.
"""
import argparse
import base64
import json
import secrets
import re
import signal
import subprocess
import sys
import tempfile
import time
import threading
import uuid
import webbrowser
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from process_ticket import (
    build_draft,
    evidence_chunks,
    image_bytes,
    local_models,
    process,
    redactor,
    review_markdown,
    ticket_source,
    validate_summary,
)

ROOT = Path(__file__).resolve().parents[1]
MAX_UPLOAD = 64 * 1024 * 1024


MAX_MANUAL_JOBS = 6
MAX_ACTION = 32 * 1024
MAX_EVIDENCE = 1024 * 1024
OCR_BUDGET_SECONDS = 20
MEDIA_SECRET = re.compile(r"(?im)^(\s*(?:access |refresh |auth )?token\s*[:=]\s*)\S+")


class ReviewConflict(ValueError):
    pass


class ReviewCanceled(Exception):
    pass


def run_local(command, cancel, timeout, data=None):
    """Give cancellation and timeouts ownership of the native subprocess tree."""
    deadline = time.monotonic() + timeout
    with subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, start_new_session=True,
    ) as child, ThreadPoolExecutor(max_workers=1) as io:
        # Communicate once so a slow child startup cannot strand a partially written image
        # in the input pipe. Cancellation kills the process group and unblocks that call.
        exchange = io.submit(child.communicate, data)
        while not cancel.is_set() and time.monotonic() < deadline:
            try:
                output, _ = exchange.result(timeout=0.1)
                if child.returncode:
                    raise subprocess.CalledProcessError(child.returncode, command)
                return output
            except FutureTimeout:
                continue
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        if cancel.is_set():
            raise ReviewCanceled
        raise subprocess.TimeoutExpired(command, timeout)


def manual_record(evidence, scrub, data):
    title, body, state = (data.get(name, "") for name in ("title", "body", "state"))
    if (
        not isinstance(title, str) or len(title) > 160
        or not isinstance(body, str) or len(body) > 2400
        or len(body.split()) > 120
        or state not in ("unresolved", "documented")
    ):
        raise ValueError("Choose a review state and keep the draft within 120 words.")
    originals = {item["id"]: item["text"] for item in evidence["sourceReferences"]}

    def literal(role):
        selection = data.get(role)
        if selection is None:
            return None
        if not isinstance(selection, dict):
            raise ValueError("Choose a message and its literal excerpt.")
        key, excerpt = selection.get("id"), selection.get("excerpt")
        if (
            not isinstance(key, str) or not isinstance(excerpt, str)
            or not 16 <= len(excerpt.strip()) <= 2000
            or excerpt.strip() not in originals.get(key, "")
        ):
            raise ValueError("Copy a literal excerpt of at least 16 characters from the selected message.")
        return {"sources": [key], "evidence": excerpt.strip(), "text": excerpt.strip()}

    support, action, outcome = (literal(role) for role in ("support", "action", "outcome"))
    if state == "documented":
        if not action or not outcome:
            raise ValueError("Select evidence for both the recorded action and the reported result.")
        # Same-message roles are valid. The T91 checks cover literal support and known
        # closure/pending patterns. The reviewer is responsible for semantic agreement.
        try:
            validate_summary({
                "title": "Recorded fix", "summary": action["text"], "conclusion": outcome["text"],
                "draftNote": dict(action), "resolutionStatus": "documented", "actions": [action],
                "verification": [outcome], "conclusionSources": list(dict.fromkeys(
                    action["sources"] + outcome["sources"]
                )), "openQuestions": [],
            }, evidence["sourceReferences"], scrub)
        except ValueError as error:
            raise ValueError("Choose an actual completed action and a reported technical result.") from error

    visual = data.get("visual", False)
    if not isinstance(visual, bool) or (
        visual and not (evidence["imageObservations"] or evidence["missingMedia"] or evidence["imagesSkippedByChoice"])
    ):
        raise ValueError("Check the original screenshot before confirming an observation.")
    return {
        "authoredBy": "reviewer", "state": state, "title": scrub(title), "body": scrub(body),
        "support": support, "action": action, "outcome": outcome, "originalImageChecked": visual,
        "source": evidence["source"], "sourceIssue": evidence["sourceIssue"],
        "imageObservations": evidence["imageObservations"], "missingMedia": evidence["missingMedia"],
    }


def manual_draft(record):
    if not any(record[role] for role in ("support", "action", "outcome", "originalImageChecked")):
        raise ValueError("Select supporting evidence or check the original screenshot before previewing.")
    if not record["title"].strip() or not record["body"].strip():
        raise ValueError("Enter a title and a short draft before previewing.")
    # Keep the reviewer-authored prose as entered. T91's automatic path can append
    # a verification sentence from the model, which manual review does not need.
    draft = build_draft({
        "title": record["title"], "draftNote": {"text": record["body"]},
        "resolutionStatus": "not_recorded",
    }, {})
    draft.update(source=record["source"], sourceIssue=record["sourceIssue"])
    return draft


def write_private(folder, name, text):
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(text)
            stream.close()
            temporary.replace(folder / name)
        finally:
            temporary.unlink(missing_ok=True)


def default_output():
    return Path.home() / "Library/Application Support/Jones IT Zendesk Helper/Reviews"


class ReviewServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, output, processor=process):
        # A bind failure can call server_close during base initialization.
        self.ocr_workspace = None
        super().__init__(address, ReviewHandler)
        self.token = secrets.token_urlsafe(32)
        self.output = output
        self.processor = processor
        self.jobs = {}
        self.job_lock = threading.Lock()

    def server_close(self):
        super().server_close()
        if self.ocr_workspace:
            self.ocr_workspace.cleanup()

    @property
    def origin(self):
        return "http://127.0.0.1:" + str(self.server_port)

    def start_review(self, ticket, read_images, mode="automatic"):
        with self.job_lock:
            if any(job["state"] in ("running", "canceling") for job in self.jobs.values()):
                return None
            if mode == "manual":
                # Keep automatic results available for the lifetime of the server.
                manual_keys = [key for key, job in self.jobs.items() if job["mode"] == "manual"]
                if len(manual_keys) >= MAX_MANUAL_JOBS:
                    self.jobs.pop(manual_keys[0])
            key = uuid.uuid4().hex
            self.jobs[key] = {
                "id": key,
                "state": "running",
                "stage": "Preparing evidence" if mode == "manual" else "Checking local models",
                "mode": mode,
            }
            if mode == "manual":
                self.jobs[key]["_cancel"] = threading.Event()
        worker = self.prepare_manual if mode == "manual" else self.run_review
        thread = threading.Thread(target=worker, args=(key, ticket, read_images), daemon=True)
        thread.start()
        return key

    def run_review(self, key, ticket, read_images):
        def progress(message):
            with self.job_lock:
                self.jobs[key]["stage"] = message

        try:
            self.output.mkdir(parents=True, exist_ok=True, mode=0o700)
            folder = self.output / key
            folder.mkdir(mode=0o700)
            result = self.processor(
                ticket,
                folder,
                "mistral:latest",
                "qwen2.5vl:3b",
                analyze_images=read_images,
                progress=progress,
            )
            with self.job_lock:
                self.jobs[key].update(
                    state="ready",
                    stage="Review ready",
                    result=result,
                    folder=str(folder),
                )
        except Exception as error:
            # Keep the chosen file untouched. Do not log its body or a full traceback.
            with self.job_lock:
                self.jobs[key].update(
                    state="error", stage="Review stopped", error=str(error)
                )


    def ocr_binary(self, cancel):
        if sys.platform != "darwin":
            return None
        # Use the configured tools directly. Invoking the system swiftc shim on a
        # Mac without tools can open an installer prompt.
        try:
            developer = run_local(["/usr/bin/xcode-select", "-p"], cancel, 2).decode().strip()
            compiler = Path(developer) / "usr/bin/swiftc"
            if not developer or not compiler.is_file():
                return None
            if not self.ocr_workspace:
                self.ocr_workspace = tempfile.TemporaryDirectory(prefix="local-review-ocr-")
            binary = Path(self.ocr_workspace.name) / "read-image"
            if not binary.is_file():
                pending = binary.with_suffix(".building")
                try:
                    sdk = run_local(["/usr/bin/xcrun", "--sdk", "macosx", "--show-sdk-path"],
                                    cancel, 5).decode().strip()
                    run_local([str(compiler), "-sdk", sdk, "-O",
                               str(ROOT / "scripts/local_review_ocr.swift"),
                               "-o", str(pending)], cancel, 35)
                    pending.replace(binary)
                finally:
                    pending.unlink(missing_ok=True)
            return binary
        except (OSError, subprocess.SubprocessError, UnicodeError):
            return None

    def prepare_manual(self, key, ticket, read_images):
        cancel = self.jobs[key]["_cancel"]
        try:
            scrub_ticket = redactor(ticket)

            def scrub(text):
                return scrub_ticket(MEDIA_SECRET.sub(r"\1[SECRET]", text))

            references = []
            if any(comment.get("body", "").strip() for comment in ticket["comments"]):
                _, references = evidence_chunks(ticket, scrub)
            if sum(len(row["text"]) for row in references) > MAX_EVIDENCE:
                raise ValueError("This message history is too large for manual review. Choose a smaller export.")
            source, issue = ticket_source(ticket)
            observations, missing = [], []
            media = ticket.get("media", [])
            has_embedded_images = any(isinstance(item.get("dataUrl"), str) and
                                      item["dataUrl"].startswith("data:image/")
                                      for item in media)
            binary = self.ocr_binary(cancel) if read_images and has_embedded_images else None
            deadline = time.monotonic() + OCR_BUDGET_SECONDS
            if read_images:
                for index, item in enumerate(media, 1):
                    if cancel.is_set():
                        raise ReviewCanceled
                    image_id = "image-" + str(index).zfill(3)
                    reason = "Apple Vision OCR unavailable. Check the original screenshot."
                    remaining = deadline - time.monotonic()
                    if binary and remaining <= 0:
                        missing.append({"id": image_id, "reason": "OCR time limit reached. Check the original screenshot."})
                        continue
                    try:
                        if not isinstance(item.get("dataUrl", ""), str):
                            raise ValueError("Image bytes unavailable")
                        raw = base64.b64decode(image_bytes(item, None, False), validate=True)
                        if binary:
                            result = run_local([str(binary)], cancel, min(5, remaining), raw)
                            notes = scrub(result.decode()).strip()
                            if notes:
                                observations.append({"id": image_id, "notes": notes, "verified": False})
                                continue
                            reason = "No readable text. Check the original screenshot."
                    except (ValueError, OSError, subprocess.SubprocessError):
                        reason = "Image unavailable, unreadable or timed out. Check the original screenshot."
                    missing.append({"id": image_id, "reason": reason})
            skipped = len(media) - len(observations) - len(missing)
            prepared = {
                "source": source, "sourceIssue": issue, "sourceReferences": references,
                "imageObservations": observations, "missingMedia": missing,
                "sourceCommentCount": len(ticket["comments"]), "imagesAnalyzed": len(observations),
                "imagesSkippedByChoice": skipped,
            }
            with self.job_lock:
                if cancel.is_set():
                    raise ReviewCanceled
                self.jobs[key].update(state="prepared", stage="Evidence ready",
                                      evidence=prepared, _scrub=scrub)
        except ReviewCanceled:
            with self.job_lock:
                self.jobs[key].update(state="canceled", stage="Review canceled")
        except Exception as error:
            message = str(error) if isinstance(error, ValueError) else "Evidence could not be prepared."
            with self.job_lock:
                self.jobs[key].update(state="error", stage="Review stopped", error=message)

    def assisted_action(self, key, action, data):
        with self.job_lock:
            job = self.jobs.get(key, {})
            if job.get("mode") != "manual":
                raise LookupError
            if action == "cancel":
                if job["state"] in ("running", "canceling"):
                    job["_cancel"].set()
                    job.update(state="canceling", stage="Canceling review")
                else:
                    self.jobs.pop(key)
                return {"state": self.jobs.get(key, {}).get("state", "canceled")}
            if job["state"] != "prepared":
                raise ReviewConflict("Prepare the evidence before continuing.")
            record = manual_record(job["evidence"], job["_scrub"], data)
            folder = self.output / key
            if action == "record":
                write_private(folder, "review-record.json", json.dumps(record, indent=2) + "\n")
                return {"saved": True}
            draft = manual_draft(record)
            if action == "preview":
                nonce = secrets.token_urlsafe(24)
                job["_preview"] = (nonce, data)
                return {"preview": nonce, "draft": draft}
            nonce = data.pop("preview", None)
            if (nonce, data) != job.get("_preview"):
                raise ReviewConflict("Preview the current draft before confirming.")
            markdown = review_markdown(draft)
            if nonce != job.get("_confirmed"):
                write_private(folder, "notion-draft.md", markdown)
                job["_confirmed"] = nonce
            return {"draft": draft, "markdown": markdown}


class ReviewHandler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def send(self, status, data, mime="application/json; charset=utf-8", filename=None):
        body = json.dumps(data).encode() if isinstance(data, dict) else data
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; connect-src 'self'; script-src 'self'; style-src 'self'; img-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        )
        if filename:
            self.send_header(
                "Content-Disposition", 'attachment; filename="' + filename + '"'
            )
        self.end_headers()
        self.wfile.write(body)

    def allowed(self, token=False):
        # Exact Host blocks DNS rebinding. Foreign websites cannot authorize a local job.
        if self.headers.get("Host") != self.server.origin.removeprefix("http://"):
            return False
        origin = self.headers.get("Origin")
        if origin and origin != self.server.origin:
            return False
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            return False
        return not token or secrets.compare_digest(
            self.headers.get("X-Review-Token", ""), self.server.token
        )

    def do_GET(self):
        if not self.allowed():
            return self.send(
                403, {"error": "Open this reviewer through its 127.0.0.1 address."}
            )
        path = urlsplit(self.path).path
        assets = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/app.js": ("app.js", "text/javascript; charset=utf-8"),
            "/style.css": ("style.css", "text/css; charset=utf-8"),
        }
        if path in assets:
            name, mime = assets[path]
            return self.send(200, (ROOT / "local-review" / name).read_bytes(), mime)
        if path == "/health":
            return self.send(200, {"application": "Jones IT local ticket review"})
        if path == "/api/session":
            return self.send(200, {"token": self.server.token})
        if not self.allowed(token=True):
            return self.send(
                403, {"error": "Reload the local reviewer before continuing."}
            )
        if path == "/api/status":
            try:
                models = local_models()
                ready = all(
                    name in models for name in ["mistral:latest", "qwen2.5vl:3b"]
                )
                return self.send(
                    200,
                    {
                        "ready": ready,
                        "message": (
                            "Local models ready."
                            if ready
                            else "A required model is missing."
                        ),
                    },
                )
            except Exception:
                return self.send(
                    200,
                    {
                        "ready": False,
                        "message": "Start Ollama on this Mac, then refresh this page.",
                    },
                )
        parts = path.strip("/").split("/")
        if len(parts) in (3, 4) and parts[:2] == ["api", "jobs"]:
            with self.server.job_lock:
                job = dict(self.server.jobs.get(parts[2], {}))
            if not job:
                return self.send(
                    404,
                    {
                        "error": "This review is no longer in memory. Your downloaded review files are unchanged."
                    },
                )
            if len(parts) == 3:
                return self.send(
                    200, {key: value for key, value in job.items() if key != "folder" and not key.startswith("_")}
                )
            name = parts[3]
            if job["state"] == "ready" and name in [
                "notion-draft.md",
                "processed.json",
            ]:
                content = (Path(job["folder"]) / name).read_bytes()
                return self.send(
                    200,
                    content,
                    (
                        "text/markdown; charset=utf-8"
                        if name.endswith(".md")
                        else "application/json"
                    ),
                    name,
                )
        self.send(404, {"error": "Not found."})

    def do_POST(self):
        if not self.allowed(token=True):
            return self.send(
                403, {"error": "The request did not come from this local review page."}
            )
        path = urlsplit(self.path).path
        match = re.fullmatch(r"/api/jobs/([a-f0-9]{32})/(record|preview|confirm|cancel)", path)
        if path != "/api/jobs" and not match:
            return self.send(404, {"error": "Not found."})
        if match:
            self.connection.settimeout(15)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= (MAX_ACTION if match else MAX_UPLOAD):
                return self.send(
                    413, {"error": "Choose a ticket export smaller than 64 MB."}
                )
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Unsupported request structure")
            if match:
                result = self.server.assisted_action(*match.groups(), data)
                return self.send(200, result)
            mode = data.get("mode", "automatic")
            if mode not in ("automatic", "manual"):
                raise ValueError("Choose a review mode.")
            ticket = data.get("ticket")
            if (
                not isinstance(ticket, dict)
                or not isinstance(ticket.get("comments"), list)
                or not ticket["comments"]
            ):
                raise ValueError(
                    "Choose a raw Zendesk Helper export containing messages."
                )
            if len(ticket["comments"]) > 5000 or any(
                not isinstance(c, dict) or not isinstance(c.get("body", ""), str)
                for c in ticket["comments"]
            ):
                raise ValueError(
                    "This export has an unsupported message structure or too many messages."
                )
            read_images = data.get("readImages", True)
            if not isinstance(read_images, bool):
                raise ValueError("Choose whether to read images.")
            if mode == "manual" and (
                not isinstance(ticket.get("media", []), list)
                or any(not isinstance(item, dict) for item in ticket.get("media", []))
                or not isinstance(ticket.get("title", ""), str)
                or any(not isinstance(ticket.get(field, ""), str) for field in ("organization", "requester"))
                or sum(len(c.get("body", "")) for c in ticket["comments"]) > MAX_EVIDENCE
            ):
                raise ValueError("Unsupported export or oversized history.")
        except LookupError:
            return self.send(404, {"error": "This manual review is no longer available."})
        except ReviewConflict as error:
            return self.send(409, {"error": str(error)})
        except (ValueError, TypeError, RecursionError) as error:
            if match:
                return self.send(400, {"error": str(error)})
            return self.send(
                400,
                {
                    "error": "Choose a valid raw ticket JSON export. The file was not changed."
                },
            )
        except OSError:
            return self.send(500, {"error": "Could not read or save the review. Try again."})
        key = self.server.start_review(ticket, read_images, mode)
        if key is None:
            return self.send(
                409,
                {
                    "error": "A review is already running. Wait for it to finish before starting another."
                },
            )
        self.send(202, {"id": key})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8769)
    parser.add_argument("--output", type=Path, default=default_output())
    parser.add_argument(
        "--open",
        action="store_true",
        help="Open the local page in your default browser",
    )
    args = parser.parse_args()
    run_file = default_output().parent / ".review-server.json"
    try:
        previous = json.loads(run_file.read_text())
        url = urlsplit(previous["url"])
        if (
            url.scheme == "http"
            and url.hostname == "127.0.0.1"
            and url.port
            and not url.username
        ):
            with urllib.request.urlopen(
                previous["url"] + "/health", timeout=1
            ) as response:
                if (
                    json.load(response).get("application")
                    == "Jones IT local ticket review"
                ):
                    print("Reviewer already running: " + previous["url"], flush=True)
                    if args.open:
                        webbrowser.open(previous["url"])
                    return
    except (OSError, ValueError, KeyError):
        pass
    try:
        server = ReviewServer(("127.0.0.1", args.port), args.output)
    except OSError:
        # Another local tool may use the preferred port. Do not stop or modify it.
        server = ReviewServer(("127.0.0.1", 0), args.output)
    run_file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    run_file.write_text(json.dumps({"url": server.origin, "pid": os.getpid()}))
    run_file.chmod(0o600)
    print("Local ticket review: " + server.origin, flush=True)
    print("Review files: " + str(args.output), flush=True)
    print("Stop with Control+C. No ticket is published to Notion.", flush=True)
    if args.open:
        webbrowser.open(server.origin)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if run_file.exists():
            run_file.unlink()


if __name__ == "__main__":
    main()
