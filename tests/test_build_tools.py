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


if __name__ == "__main__":
    unittest.main()
