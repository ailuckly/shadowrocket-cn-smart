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

# Guard against partial/corrupted upstream releases that silently drop large chunks of rules.
MAX_SHRINK_RATIO = 0.20


def fetch_bytes(url: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "shadowrocket-cn-smart-upstream-sync/2.1"},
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


def check_shrink_guard(
    fetched: list[tuple[dict, bytes, str]],
    data_dir: Path,
    *,
    allow_shrink: bool = False,
) -> None:
    """Reject sudden >20% line-count drops relative to the current locked snapshot."""
    if allow_shrink:
        return
    for item, content, _digest in fetched:
        new_lines = [l for l in content.decode("utf-8").splitlines() if l.strip()]
        min_entries = item.get("min_entries", 1)
        if len(new_lines) < min_entries:
            raise ValueError(
                f"Upstream {item['name']} has {len(new_lines)} entries (< min_entries={min_entries})"
            )
        existing = data_dir / f"{item['name']}.list"
        if existing.exists():
            old_lines = [l for l in existing.read_text(encoding="utf-8").splitlines() if l.strip()]
            if old_lines and len(new_lines) < len(old_lines) * (1.0 - MAX_SHRINK_RATIO):
                raise ValueError(
                    f"Upstream {item['name']} shrank from {len(old_lines)} to {len(new_lines)} "
                    f"entries (>{int(MAX_SHRINK_RATIO * 100)}% drop); pass --allow-shrink after review"
                )


def validate_snapshot(manifest: dict, fetched: list[tuple[dict, bytes, str]]) -> None:
    """Run the full build AND exhaustive static verifier against the candidate snapshot in a scratch copy.

    Raises whatever build.py or verify_static.py raises (unsupported upstream syntax, rule conflicts,
    hijacked domestic banking/super-app domains, checksum mismatch, min_entries violation), so a bad
    upstream never replaces a working snapshot.
    """
    spec = importlib.util.spec_from_file_location("_build_check", ROOT / "scripts" / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)

    vs_spec = importlib.util.spec_from_file_location("_vs_check", ROOT / "scripts" / "verify_static.py")
    verify_static = importlib.util.module_from_spec(vs_spec)
    vs_spec.loader.exec_module(verify_static)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        config_dir = tmp / "config"
        data_dir = tmp / "data"
        rules_dir = tmp / "rules"
        dist_dir = tmp / "dist"
        shutil.copytree(CONFIG_DIR, config_dir)
        shutil.copytree(ROOT / "modules", tmp / "modules")
        data_dir.mkdir()
        candidate = json.loads(json.dumps(manifest))
        by_name = {item["name"]: (content, digest) for item, content, digest in fetched}
        for item in candidate["files"]:
            content, digest = by_name[item["name"]]
            (data_dir / f"{item['name']}.list").write_bytes(content)
            item["sha256"] = digest
        (config_dir / "sources.json").write_text(json.dumps(candidate), encoding="utf-8")

        build.ROOT = tmp
        build.CONFIG_DIR = config_dir
        build.DATA_DIR = data_dir
        build.RULES_DIR = rules_dir
        build.DIST_DIR = dist_dir
        outputs = build.render_all()
        for out_path, body in outputs.items():
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(body.encode("utf-8"))

        verify_static.ROOT = tmp
        verify_static.build = build
        verify_static.run_all_checks(tmp)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--revision",
        help="Pin to a specific upstream commit SHA instead of querying GitHub API",
    )
    parser.add_argument(
        "--allow-shrink",
        action="store_true",
        help="Allow >20%% upstream entry reduction after manual review",
    )
    args = parser.parse_args()

    manifest = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    repo_url = manifest["repository"]
    owner_repo = repo_url.rstrip("/").split("github.com/", 1)[1]
    branch = manifest.get("upstream_branch", "meta")
    revision = args.revision or resolve_latest_commit(repo_url, branch)

    changed = revision != manifest["revision"]
    fetched = []
    for item in manifest["files"]:
        raw_url = (
            f"https://raw.githubusercontent.com/{owner_repo}/{revision}/{item['path']}"
        )
        content = fetch_bytes(raw_url)
        if not content.strip():
            raise ValueError(f"Empty upstream file: {raw_url}")
        fetched.append((item, content, hashlib.sha256(content).hexdigest()))

    check_shrink_guard(fetched, DATA_DIR, allow_shrink=args.allow_shrink)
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
