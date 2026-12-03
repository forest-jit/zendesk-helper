#!/usr/bin/env python3
"""Check the committed paths between an approved base and a proposed head."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


FULL_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


def git(repo, *args):
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", str(repo), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    ).stdout


def read_claim(path):
    claim = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(claim, dict) or set(claim) != {"base", "paths"}:
        raise ValueError("Claim must contain base and paths.")
    paths = claim["paths"]
    if not isinstance(paths, list):
        raise ValueError("Claim paths must be a list of exact Git paths.")
    for name in paths:
        if (
            not isinstance(name, str)
            or "\0" in name
            or set(name.split("/")) & {"", ".", ".."}
        ):
            raise ValueError(f"Invalid repository-relative path: {name!r}")
    return claim["base"], set(paths)


def verify_commit(repo, sha):
    if not isinstance(sha, str) or not FULL_SHA.fullmatch(sha):
        raise ValueError("Use full lowercase commit IDs for base and head.")
    resolved = git(repo, "rev-parse", "--verify", f"{sha}^{{commit}}").strip()
    if resolved.decode("ascii") != sha:
        raise ValueError(f"Expected an exact commit ID: {sha}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--claim", type=Path, required=True, help="Coordinator-owned JSON file")
    parser.add_argument("--head", required=True, help="Full commit ID to test")
    args = parser.parse_args()

    try:
        base, allowed_paths = read_claim(args.claim)
        verify_commit(args.repo, base)
        verify_commit(args.repo, args.head)
        git(args.repo, "merge-base", "--is-ancestor", base, args.head)
        changed = git(
            args.repo, "diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--no-relative",
            "--ignore-submodules=none", "--name-only", "-z", base, args.head, "--",
        )
        changed_paths = {os.fsdecode(path) for path in changed.split(b"\0") if path}
    except subprocess.CalledProcessError as error:
        message = os.fsdecode(error.stderr).strip()
        print(message or "The approved base must be an ancestor of the head.", file=sys.stderr)
        return 2
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2

    outside = changed_paths - allowed_paths
    print(json.dumps({
        "base": base,
        "head": args.head,
        "changed": sorted(changed_paths),
        "outside_reservation": sorted(outside),
    }, indent=2))
    return 1 if outside else 0


if __name__ == "__main__":
    sys.exit(main())
