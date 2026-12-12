#!/usr/bin/env python3
"""Fetch latest upstream MetaCubeX/meta-rules-dat snapshots and update config/sources.json.

Intended for scheduled GitHub Actions (.github/workflows/sync-upstream.yml) or manual updates.
Does NOT run automatically during offline tests.
"""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "config"
SOURCES_PATH = CONFIG_DIR / "sources.json"
DATA_DIR = ROOT / "data"


def fetch_bytes(url: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "shadowrocket-cn-smart-upstream-sync/2.0"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def resolve_latest_commit(repo_url: str, branch: str) -> str:
    owner_repo = repo_url.rstrip("/").split("github.com/", 1)[1]
    api_url = f"https://api.github.com/repos/{owner_repo}/commits/{branch}"
    payload = json.loads(fetch_bytes(api_url).decode("utf-8"))
    sha = payload["sha"]
    if len(sha) != 40:
        raise ValueError(f"Unexpected commit SHA: {sha!r}")
    return sha


def validate_snapshot(manifest: dict, fetched: list[tuple[dict, bytes, str]]) -> None:
    """Run the full build against the candidate snapshot in a scratch copy.

    Raises whatever the build raises (unsupported upstream syntax, rule conflicts,
    checksum mismatch), so a bad upstream never replaces a working snapshot.
    """
    spec = importlib.util.spec_from_file_location("_build_check", ROOT / "scripts" / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        config_dir = tmp / "config"
        data_dir = tmp / "data"
        shutil.copytree(CONFIG_DIR, config_dir)
        data_dir.mkdir()
        candidate = json.loads(json.dumps(manifest))
        by_name = {item["name"]: (content, digest) for item, content, digest in fetched}
        for item in candidate["files"]:
            content, digest = by_name[item["name"]]
            (data_dir / f"{item['name']}.list").write_bytes(content)
            item["sha256"] = digest
        (config_dir / "sources.json").write_text(json.dumps(candidate), encoding="utf-8")
        build.CONFIG_DIR = config_dir
        build.DATA_DIR = data_dir
        build.render_all()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--revision",
        help="Pin to a specific upstream commit SHA instead of querying GitHub API",
    )
    args = parser.parse_args()

    manifest = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    repo_url = manifest["repository"]
    owner_repo = repo_url.rstrip("/").split("github.com/", 1)[1]
    branch = manifest.get("upstream_branch", "meta")
    revision = args.revision or resolve_latest_commit(repo_url, branch)

    changed = revision != manifest["revision"]
    # Download the whole batch and build it in a scratch copy before touching
    # data/, so a failed fetch or an unbuildable upstream keeps the old snapshot.
    fetched = []
    for item in manifest["files"]:
        raw_url = (
            f"https://raw.githubusercontent.com/{owner_repo}/{revision}/{item['path']}"
        )
        content = fetch_bytes(raw_url)
        if not content.strip():
            raise ValueError(f"Empty upstream file: {raw_url}")
        fetched.append((item, content, hashlib.sha256(content).hexdigest()))

    candidate = dict(manifest, revision=revision)
    validate_snapshot(candidate, fetched)

    staged = []
    try:
        for item, content, digest in fetched:
            target = DATA_DIR / f"{item['name']}.list"
            if digest == item["sha256"] and target.exists() and target.read_bytes() == content:
                continue
            tmp = target.with_name(target.name + ".sync-tmp")
            tmp.write_bytes(content)
            staged.append((tmp, target, item, digest))
    except BaseException:
        for tmp, *_ in staged:
            tmp.unlink(missing_ok=True)
        raise

    for tmp, target, item, digest in staged:
        os.replace(tmp, target)
        item["sha256"] = digest
        changed = True
    for item, content, digest in fetched:
        print(f"Synced {item['name']}.list ({len(content):,} bytes, sha256={digest[:12]}...)")

    if changed:
        manifest["revision"] = revision
        manifest["date"] = date.today().isoformat()
        SOURCES_PATH.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"Updated config/sources.json to revision {revision[:12]} ({manifest['date']}).")
    else:
        print(f"Upstream already up-to-date at {revision[:12]}.")


if __name__ == "__main__":
    main()
