"""Build tooling: read-only --check for profiles, and first-match-safe dedupe."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "scripts/build.py"
spec = importlib.util.spec_from_file_location("build", BUILD)
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


def first_match(rules: list[str], domain: str) -> str | None:
    """Policy of the first DOMAIN / SUFFIX / KEYWORD rule matching `domain`."""
    for rule in rules:
        parts = rule.split(",")
        kind = parts[0]
        if kind == "DOMAIN" and domain == parts[1]:
            return parts[2]
        if kind == "DOMAIN-SUFFIX" and (domain == parts[1] or domain.endswith("." + parts[1])):
            return parts[2]
        if kind == "DOMAIN-KEYWORD" and parts[1] in domain:
            return parts[2]
    return None


class DedupePriorityTests(unittest.TestCase):
    def assert_same_routing(self, rules: list[str], domains: list[str]):
        out = build.collapse_duplicate_targets(rules)
        for d in domains:
            with self.subTest(domain=d):
                self.assertEqual(first_match(out, d), first_match(rules, d))
        return out

    def test_keyword_between_exact_and_suffix_keeps_exact(self):
        rules = [
            "DOMAIN,a.example,PROXY",
            "DOMAIN-KEYWORD,example,DIRECT",
            "DOMAIN-SUFFIX,a.example,PROXY",
        ]
        out = self.assert_same_routing(rules, ["a.example", "b.a.example", "c.example"])
        self.assertIn("DOMAIN,a.example,PROXY", out)

    def test_rule_set_between_exact_and_suffix_keeps_exact(self):
        rules = [
            "DOMAIN,a.example,PROXY",
            "RULE-SET,https://example.invalid/list,DIRECT",
            "DOMAIN-SUFFIX,a.example,PROXY",
        ]
        out = build.collapse_duplicate_targets(rules)
        self.assertEqual(out, rules)

    def test_no_resolve_ip_rules_do_not_block_collapse(self):
        rules = [
            "DOMAIN,a.example,PROXY",
            "# comment",
            "IP-CIDR,10.0.0.0/8,DIRECT,no-resolve",
            "IP-CIDR6,fc00::/7,DIRECT,no-resolve",
            "DOMAIN-SUFFIX,a.example,PROXY",
        ]
        out = self.assert_same_routing(rules, ["a.example", "b.a.example"])
        self.assertNotIn("DOMAIN,a.example,PROXY", out)
        self.assertIn("DOMAIN-SUFFIX,a.example,PROXY", out)

    def test_ip_rule_that_resolves_blocks_collapse(self):
        rules = [
            "DOMAIN,a.example,PROXY",
            "IP-CIDR,1.2.3.0/24,DIRECT",
            "DOMAIN-SUFFIX,a.example,PROXY",
        ]
        self.assertEqual(build.collapse_duplicate_targets(rules), rules)

    def test_adjacent_exact_and_suffix_still_collapse(self):
        rules = ["DOMAIN,a.example,PROXY", "DOMAIN-SUFFIX,a.example,PROXY"]
        self.assertEqual(
            build.collapse_duplicate_targets(rules), ["DOMAIN-SUFFIX,a.example,PROXY"]
        )


class ProfileCheckIsReadOnlyTests(unittest.TestCase):
    def run_build(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(BUILD), *args],
            capture_output=True,
            text=True,
            cwd=ROOT,
        )

    def snapshot(self, folder: Path) -> dict[str, bytes]:
        return {p.name: p.read_bytes() for p in sorted(folder.iterdir())}

    def test_check_profile_never_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            profile = tmp / "profile.json"
            profile.write_text(
                json.dumps({"output_prefix": "Check-Test", "with_groups": True}),
                encoding="utf-8",
            )

            # Missing outputs: check fails and creates nothing.
            before = self.snapshot(tmp)
            res = self.run_build("--check", "--profile", str(profile))
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Check-Test-Offline.conf", res.stderr)
            self.assertEqual(self.snapshot(tmp), before)

            # Build, then check passes without touching anything.
            res = self.run_build("--profile", str(profile))
            self.assertEqual(res.returncode, 0, res.stderr)
            built = self.snapshot(tmp)
            self.assertEqual(len(built), 3)
            res = self.run_build("--check", "--profile", str(profile))
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(self.snapshot(tmp), built)

            # Stale output: check fails and leaves the stale bytes in place.
            stale = tmp / "Check-Test-Online.conf"
            stale.write_bytes(b"stale")
            res = self.run_build("--check", "--profile", str(profile))
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Check-Test-Online.conf", res.stderr)
            self.assertEqual(stale.read_bytes(), b"stale")


check_spec = importlib.util.spec_from_file_location("check_remote", ROOT / "scripts/check_remote.py")
check_remote = importlib.util.module_from_spec(check_spec)
check_spec.loader.exec_module(check_remote)
MANIFEST = json.loads((ROOT / "config/sources.json").read_text(encoding="utf-8"))


class RemoteCheckTests(unittest.TestCase):
    """Offline: the remote check sees every list the online editions load."""

    def setUp(self):
        self.repo = MANIFEST["project_repo"]
        self.branch = MANIFEST["project_branch"]

    def test_finds_service_rule_sets_and_domain_sets(self):
        paths, unexpected = check_remote.referenced_paths(ROOT, self.repo, self.branch)
        self.assertEqual(unexpected, [])
        self.assertIn("rules/services/bilibili-intl.list", paths)
        self.assertIn("rules/proxy-domains.txt", paths)
        for rel in paths:
            with self.subTest(path=rel):
                self.assertTrue((ROOT / rel).exists())

    def test_reports_404_and_mismatch(self):
        def fake_fetch(url):
            if url.endswith("bilibili-intl.list"):
                return None
            if url.endswith("proxy-domains.txt"):
                return b"stale"
            return (ROOT / url.split(f"/{self.branch}/", 1)[1]).read_bytes()

        problems = check_remote.check(ROOT, self.repo, self.branch, self.branch, fake_fetch)
        self.assertEqual(
            sorted(problems),
            ["404: rules/services/bilibili-intl.list", "differs from local: rules/proxy-domains.txt"],
        )

    def test_remote_timeout_does_not_hide_other_bad_links(self):
        def fetch(url):
            if url.endswith("proxy-domains.txt"):
                raise TimeoutError("timed out")
            if url.endswith("tailscale-template.module"):
                return None
            return (ROOT / url.split(f"/{self.branch}/", 1)[1]).read_bytes()

        problems = check_remote.check(ROOT, self.repo, self.branch, self.branch, fetch)
        self.assertCountEqual(problems, [
            "unable to fetch rules/proxy-domains.txt: timed out",
            "404: modules/tailscale-template.module",
        ])

    def test_historical_tag_requires_matching_snapshot_but_allows_main_to_advance(self):
        tag = "v2.1.0"
        def snapshot(url):
            prefix = f"https://raw.githubusercontent.com/{self.repo}/{tag}/"
            self.assertTrue(url.startswith(prefix))
            return (ROOT / url.removeprefix(prefix)).read_bytes()

        self.assertEqual(check_remote.check(ROOT, self.repo, self.branch, tag, snapshot), [])
        def newer_file(url):
            if url.endswith("/proxy-domains.txt"):
                return b"changed rules"
            return snapshot(url)

        self.assertEqual(check_remote.check(ROOT, self.repo, self.branch, tag, newer_file),
                         ["differs from local: rules/proxy-domains.txt"])
        self.assertEqual(check_remote.check(ROOT, self.repo, self.branch, self.branch,
                                           lambda url: b"new version", check_content=False), [])

    def test_availability_still_rejects_missing_empty_and_timed_out_files(self):
        def fetch(url):
            if url.endswith("/direct-domains.txt"):
                return b" \n"
            if url.endswith("/proxy-domains.txt"):
                raise TimeoutError("timed out")
            if url.endswith("/github.list"):
                return None
            return b"new version"

        problems = check_remote.check(ROOT, self.repo, self.branch, self.branch, fetch, check_content=False)
        self.assertCountEqual(problems, [
            "empty remote file: rules/direct-domains.txt",
            "unable to fetch rules/proxy-domains.txt: timed out",
            "404: rules/services/github.list",
        ])

    def test_url_to_another_branch_or_no_lists_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "dist").mkdir()
            conf = root / "dist" / "X.conf"
            conf.write_text(
                f"[Rule]\nRULE-SET,https://raw.githubusercontent.com/{self.repo}/other/rules/a.list,PROXY\n",
                encoding="utf-8",
            )
            problems = check_remote.check(root, self.repo, self.branch, self.branch, lambda url: b"x")
            self.assertTrue(any(p.startswith("unexpected URL") for p in problems), problems)
            self.assertTrue(any(p.startswith("no RULE-SET") for p in problems), problems)

            conf.write_text("[Rule]\nFINAL,PROXY\n", encoding="utf-8")
            problems = check_remote.check(root, self.repo, self.branch, self.branch, lambda url: b"x")
            self.assertEqual(len(problems), 1)
            self.assertTrue(problems[0].startswith("no RULE-SET"))


class OverlayAmbiguityTests(unittest.TestCase):
    def test_override_and_append_on_same_key_is_rejected(self):
        general = "[General]\nskip-proxy = 127.0.0.1"
        with self.assertRaises(ValueError):
            build.apply_general_overlay(
                general,
                {"general_overrides": {"skip-proxy": "10.0.0.0/8"}, "skip_proxy_append": ["10.0.0.0/8"]},
            )
        with self.assertRaises(ValueError):
            build.apply_general_overlay(
                general,
                {"general_overrides": {"always-real-ip": "*.corp"}, "always_real_ip": ["*.corp"]},
            )

    def test_separate_keys_still_merge(self):
        out = build.apply_general_overlay(
            "[General]\nskip-proxy = 127.0.0.1\nipv6 = false",
            {"general_overrides": {"ipv6": "true"}, "skip_proxy_append": ["10.0.0.0/8"]},
        )
        self.assertIn("skip-proxy = 127.0.0.1,10.0.0.0/8", out)
        self.assertIn("ipv6 = true", out)


class CuratedDuplicateTests(unittest.TestCase):
    def test_curated_cross_policy_duplicate_raises(self):
        rules = ["DOMAIN,example.com,DIRECT", "DOMAIN,example.com,PROXY"]
        with self.assertRaises(ValueError):
            build.collapse_duplicate_targets(rules, curated=frozenset(rules[1:]))
        rules = ["DOMAIN-SUFFIX,example.com,PROXY", "DOMAIN-SUFFIX,example.com,DIRECT"]
        with self.assertRaises(ValueError):
            build.collapse_duplicate_targets(rules, curated=frozenset(rules[1:]))

    def test_bulk_overlap_keeps_first_silently(self):
        rules = ["DOMAIN,example.com,PROXY", "DOMAIN,example.com,DIRECT"]
        self.assertEqual(build.collapse_duplicate_targets(rules), rules[:1])

    def test_authoritative_direct_exception_may_repeat(self):
        rules = ["DOMAIN-SUFFIX,example.cn,DIRECT", "DOMAIN-SUFFIX,example.cn,PROXY"]
        out = build.collapse_duplicate_targets(
            rules, authoritative_suffixes={"example.cn"}, curated=frozenset(rules)
        )
        self.assertEqual(out, rules[:1])

    def test_multi_group_builds_tolerate(self):
        rules = ["DOMAIN,example.com,Netflix", "DOMAIN,example.com,PROXY"]
        out = build.collapse_duplicate_targets(
            rules, allow_cross_policy_drop=True, curated=frozenset(rules)
        )
        self.assertEqual(out, rules[:1])



class SyncUpstreamAtomicTests(unittest.TestCase):
    def test_failed_download_leaves_data_and_manifest_untouched(self):
        from unittest import mock

        sync_spec = importlib.util.spec_from_file_location("sync_upstream", ROOT / "scripts/sync_upstream.py")
        sync = importlib.util.module_from_spec(sync_spec)
        sync_spec.loader.exec_module(sync)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            manifest = {
                "repository": "https://github.com/example/upstream",
                "revision": "a" * 40,
                "files": [
                    {"name": "one", "path": "one.list", "sha256": "old"},
                    {"name": "two", "path": "two.list", "sha256": "old"},
                ],
            }
            sources = tmp / "sources.json"
            sources.write_text(json.dumps(manifest), encoding="utf-8")
            (tmp / "one.list").write_bytes(b"old one")
            (tmp / "two.list").write_bytes(b"old two")
            before = {p.name: p.read_bytes() for p in tmp.iterdir()}

            def flaky(url):
                if url.endswith("two.list"):
                    raise OSError("network down")
                return b"new one"

            with mock.patch.object(sync, "SOURCES_PATH", sources), \
                 mock.patch.object(sync, "DATA_DIR", tmp), \
                 mock.patch.object(sync, "fetch_bytes", flaky), \
                 mock.patch.object(sys, "argv", ["sync", "--revision", "b" * 40]):
                with self.assertRaises(OSError):
                    sync.main()
            self.assertEqual({p.name: p.read_bytes() for p in tmp.iterdir()}, before)

    def _run_sync_with(self, mutate):
        """Sync against the real manifest, serving local data with `mutate` applied."""
        import shutil
        from unittest import mock

        sync_spec = importlib.util.spec_from_file_location("sync_upstream", ROOT / "scripts/sync_upstream.py")
        sync = importlib.util.module_from_spec(sync_spec)
        sync_spec.loader.exec_module(sync)
        manifest = json.loads((ROOT / "config/sources.json").read_text(encoding="utf-8"))
        by_path = {item["path"]: item["name"] for item in manifest["files"]}
        tmp_ctx = tempfile.TemporaryDirectory()
        tmp = Path(tmp_ctx.name)
        self.addCleanup(tmp_ctx.cleanup)
        data = tmp / "data"
        shutil.copytree(ROOT / "data", data)
        sources = tmp / "sources.json"
        shutil.copy(ROOT / "config/sources.json", sources)
        before = {p.name: p.read_bytes() for p in data.glob("*.list")} | {"sources": sources.read_bytes()}

        def serve(url):
            path = url.split(f"/{'c' * 40}/", 1)[1]
            name = by_path[path]
            return mutate(name, (ROOT / "data" / f"{name}.list").read_bytes())

        with mock.patch.object(sync, "SOURCES_PATH", sources), \
             mock.patch.object(sync, "DATA_DIR", data), \
             mock.patch.object(sync, "fetch_bytes", serve), \
             mock.patch.object(sys, "argv", ["sync", "--revision", "c" * 40]):
            error = None
            try:
                sync.main()
            except ValueError as exc:
                error = exc
        after = {p.name: p.read_bytes() for p in data.glob("*.list")} | {"sources": sources.read_bytes()}
        return error, before, after

    def test_unbuildable_upstream_keeps_old_snapshot(self):
        first = None

        def corrupt(name, content):
            nonlocal first
            first = first or name
            return content + b"Not A Domain!\n" if name == first else content

        error, before, after = self._run_sync_with(corrupt)
        self.assertIsNotNone(error)
        self.assertIn("Unsupported upstream domain", str(error))
        self.assertEqual(after, before)

    def test_buildable_upstream_updates_manifest(self):
        error, before, after = self._run_sync_with(lambda name, content: content)
        self.assertIsNone(error)
        self.assertNotEqual(after["sources"], before["sources"])  # new revision recorded
        self.assertIn(b"c" * 40, after["sources"])


if __name__ == "__main__":
    unittest.main()
