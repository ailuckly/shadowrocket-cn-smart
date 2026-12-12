#!/usr/bin/env python3
"""Fetch every repository URL that the generated configs reference and compare it to the local file.

The online editions load RULE-SET / DOMAIN-SET lists from raw.githubusercontent.com,
while the offline tests expand those lists from local files. Run this after pushing
to confirm the published copies exist and match (a missing list is a 404 that
Shadowrocket skips silently).

    python3 scripts/check_remote.py               # check against the configured branch
    python3 scripts/check_remote.py --ref my-branch   # check a pushed branch before merging

Needs network access; not part of the offline test suite.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
SCANNED = "dist/*.conf"
REMOTE_RULE_KINDS = ("RULE-SET", "DOMAIN-SET")


def remote_rule_urls(root: Path) -> list[tuple[str, str]]:
    """(config name, URL) for every RULE-SET / DOMAIN-SET line in the generated configs."""
    found = []
    for path in sorted(root.glob(SCANNED)):
        for raw in path.read_text(encoding="utf-8").splitlines():
            parts = raw.strip().split(",")
            if len(parts) >= 3 and parts[0] in REMOTE_RULE_KINDS:
                found.append((path.name, parts[1]))
    return found


def referenced_paths(root: Path, repo: str, branch: str) -> tuple[list[str], list[str]]:
    """Repo-relative paths the configs load from `branch`, and any URL pointing elsewhere."""
    prefix = f"https://raw.githubusercontent.com/{repo}/{branch}/"
    paths, unexpected = set(), []
    for conf, url in remote_rule_urls(root):
        if url.startswith(prefix) and len(url) > len(prefix):
            paths.add(url[len(prefix):])
        else:
            unexpected.append(f"{conf}: {url}")
    return sorted(paths), unexpected


def fetch(url: str) -> bytes | None:
    """Body of `url`, or None when the server answers 404."""
    req = urllib.request.Request(url, headers={"User-Agent": "shadowrocket-cn-smart-check/1"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read()
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise


def check(root: Path, repo: str, branch: str, ref: str, fetch=fetch) -> list[str]:
    paths, unexpected = referenced_paths(root, repo, branch)
    problems = [f"unexpected URL: {item}" for item in unexpected]
    if not paths:
        problems.append(f"no RULE-SET / DOMAIN-SET pointing at {repo}/{branch} found in {SCANNED}")
    for rel in paths:
        local = root / rel
        url = f"https://raw.githubusercontent.com/{repo}/{ref}/{rel}"
        remote = fetch(url)
        if remote is None:
            problems.append(f"404: {rel}")
        elif not local.exists():
            problems.append(f"no local file: {rel}")
        elif not remote.strip():
            problems.append(f"empty remote file: {rel}")
        elif remote != local.read_bytes():
            problems.append(f"differs from local: {rel}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ref", help="Branch, tag or commit to fetch instead of the configured branch")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "config/sources.json").read_text(encoding="utf-8"))
    repo, branch = manifest["project_repo"], manifest["project_branch"]
    ref = args.ref or branch
    paths, _ = referenced_paths(ROOT, repo, branch)
    problems = check(ROOT, repo, branch, ref)
    if problems:
        print(f"{len(problems)} problem(s) with the {len(paths)} remote lists at {ref}:", file=sys.stderr)
        print("  " + "\n  ".join(problems), file=sys.stderr)
        return 1
    print(f"All {len(paths)} remote files at {ref} exist and match local copies.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
