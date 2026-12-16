#!/usr/bin/env python3
"""Fetch every repository URL that the generated configs and docs reference and compare it to local files.

The online editions load RULE-SET / DOMAIN-SET lists from raw.githubusercontent.com,
and README / HTML docs link directly to published dist/*.conf and modules/*.module raw URLs.
Run this after pushing to confirm every published copy exists and matches byte-for-byte.

    python3 scripts/check_remote.py               # check against the configured branch
    python3 scripts/check_remote.py --ref my-branch   # check a pushed branch before merging
    python3 scripts/check_remote.py --availability-only   # live links for a historical release

Needs network access; not part of the offline test suite.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
SCANNED = "dist/*.conf"
DOC_GLOBS = ("README.md", "README.en.md", "docs/*.md", "docs/index.html")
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


def doc_raw_urls(root: Path, repo: str) -> list[tuple[str, str]]:
    """(doc path, URL) for every raw.githubusercontent.com/<repo>/... link in public docs."""
    pattern = re.compile(
        rf"https://raw\.githubusercontent\.com/{re.escape(repo)}/[A-Za-z0-9._/-]+"
    )
    found = []
    for glob_pat in DOC_GLOBS:
        for path in sorted(root.glob(glob_pat)):
            text = path.read_text(encoding="utf-8")
            for url in pattern.findall(text):
                found.append((str(path.relative_to(root)), url.rstrip(").,`\"'")))
    return found


def referenced_paths(root: Path, repo: str, branch: str) -> tuple[list[str], list[str]]:
    """Repo-relative paths the configs and docs load from `branch`, and any URL pointing elsewhere."""
    prefix = f"https://raw.githubusercontent.com/{repo}/{branch}/"
    paths, unexpected = set(), []
    for source_label, url in remote_rule_urls(root) + doc_raw_urls(root, repo):
        if url.startswith(prefix) and len(url) > len(prefix):
            paths.add(url[len(prefix):])
        else:
            unexpected.append(f"{source_label}: {url}")
    return sorted(paths), unexpected


def fetch(url: str) -> bytes | None:
    """Body of `url`, or None when the server answers 404."""
    req = urllib.request.Request(url, headers={"User-Agent": "shadowrocket-cn-smart-check/2"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read()
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise


def check(root: Path, repo: str, branch: str, ref: str, fetch=fetch, *, check_content=True) -> list[str]:
    rule_urls = remote_rule_urls(root)
    prefix = f"https://raw.githubusercontent.com/{repo}/{branch}/"
    has_valid_ruleset = any(u.startswith(prefix) and len(u) > len(prefix) for _, u in rule_urls)
    paths, unexpected = referenced_paths(root, repo, branch)
    problems = [f"unexpected URL: {item}" for item in unexpected]
    if not has_valid_ruleset:
        problems.append(f"no RULE-SET / DOMAIN-SET pointing at {repo}/{branch} found in {SCANNED}")
    for rel in paths:
        local = root / rel
        url = f"https://raw.githubusercontent.com/{repo}/{ref}/{rel}"
        try:
            remote = fetch(url)
        except (urllib.error.URLError, TimeoutError) as error:
            problems.append(f"unable to fetch {rel}: {error}")
            continue
        if remote is None:
            problems.append(f"404: {rel}")
        elif not local.exists():
            problems.append(f"no local file: {rel}")
        elif not remote.strip():
            problems.append(f"empty remote file: {rel}")
        elif check_content and remote != local.read_bytes():
            problems.append(f"differs from local: {rel}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ref", help="Branch, tag or commit to fetch instead of the configured branch")
    parser.add_argument("--availability-only", action="store_true",
                        help="Require nonempty downloads but allow newer remote content")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "config/sources.json").read_text(encoding="utf-8"))
    repo, branch = manifest["project_repo"], manifest["project_branch"]
    ref = args.ref or branch
    paths, _ = referenced_paths(ROOT, repo, branch)
    problems = check(ROOT, repo, branch, ref, check_content=not args.availability_only)
    if problems:
        print(f"{len(problems)} problem(s) with the {len(paths)} remote files at {ref}:", file=sys.stderr)
        print("  " + "\n  ".join(problems), file=sys.stderr)
        return 1
    result = "are available and nonempty" if args.availability_only else "match local copies"
    print(f"All {len(paths)} remote files at {ref} {result}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
