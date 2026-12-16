"""Tests for exhaustive static verifier, top_rules overrides, and upstream shrink guard."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

build_spec = importlib.util.spec_from_file_location("build", ROOT / "scripts/build.py")
build = importlib.util.module_from_spec(build_spec)
build_spec.loader.exec_module(build)

vs_spec = importlib.util.spec_from_file_location("verify_static", ROOT / "scripts/verify_static.py")
verify_static = importlib.util.module_from_spec(vs_spec)
vs_spec.loader.exec_module(verify_static)

sync_spec = importlib.util.spec_from_file_location("sync_upstream", ROOT / "scripts/sync_upstream.py")
sync_upstream = importlib.util.module_from_spec(sync_spec)
sync_spec.loader.exec_module(sync_upstream)


class ExhaustiveStaticVerifierTests(unittest.TestCase):
    def test_full_repository_static_verification_passes(self):
        stats = verify_static.run_all_checks(ROOT)
        self.assertEqual(stats["editions"], 4)
        self.assertEqual(stats["modules"], 6)
        self.assertGreater(stats["domains_verified"], 90_000)
        self.assertGreaterEqual(stats["cold_start_probes"], 200)

    def test_rejects_clash_wildcard_in_always_real_ip(self):
        good = (ROOT / "dist/Shadowrocket-CN-Smart-Online.conf").read_text(encoding="utf-8")
        bad = good.replace("*.stun.playstation.net", "+.stun.playstation.net")
        with self.assertRaisesRegex(ValueError, r"Clash '\+\.' syntax"):
            verify_static.validate_conf_ast(
                "bad.conf", bad, with_groups=False, is_online=True
            )

    def test_rejects_comma_inside_policy_regex_filter(self):
        good = (ROOT / "dist/Shadowrocket-CN-Smart-Group-Online.conf").read_text(encoding="utf-8")
        bad = good.replace("Hong ?Kong", "Hong {0,1}Kong")
        with self.assertRaisesRegex(ValueError, r"comma after/inside policy-regex-filter"):
            verify_static.validate_conf_ast(
                "bad-group.conf", bad, with_groups=True, is_online=True
            )

    def test_rejects_ip_rule_without_no_resolve(self):
        good = (ROOT / "dist/Shadowrocket-CN-Smart-Online.conf").read_text(encoding="utf-8")
        bad = good.replace("IP-CIDR,10.0.0.0/8,DIRECT,no-resolve", "IP-CIDR,10.0.0.0/8,DIRECT")
        with self.assertRaisesRegex(ValueError, r"missing no-resolve"):
            verify_static.validate_conf_ast(
                "bad-ip.conf", bad, with_groups=False, is_online=True
            )

    def test_rejects_cidr_family_mismatch(self):
        good = (ROOT / "dist/Shadowrocket-CN-Smart-Online.conf").read_text(encoding="utf-8")
        bad = good.replace("IP-CIDR6,fc00::/7,DIRECT,no-resolve", "IP-CIDR,fc00::/7,DIRECT,no-resolve")
        with self.assertRaisesRegex(ValueError, r"CIDR family mismatch"):
            verify_static.validate_conf_ast(
                "bad-family.conf", bad, with_groups=False, is_online=True
            )

    def test_adblock_mitm_blocks_quic_on_all_mitm_hosts(self):
        text = (ROOT / "modules/adblock-mitm.module").read_text(encoding="utf-8")
        secs = verify_static.parse_sections(
            text, allowed_sections=verify_static.VALID_MODULE_SECTIONS, label="adblock-mitm"
        )
        mitm_line = next(l for l in secs["[MITM]"] if l.startswith("hostname"))
        hosts = [h.strip() for h in mitm_line.split("%APPEND%", 1)[1].split(",") if h.strip()]
        self.assertEqual(
            hosts,
            ["app.bilibili.com", "api.zhihu.com", "sdkapp.uve.weibo.com", "wbapp.uve.weibo.com"],
        )
        rules = set(secs["[Rule]"])
        for h in hosts:
            self.assertIn(f"AND,((PROTOCOL,UDP),(DST-PORT,443),(DOMAIN,{h})),REJECT", rules)

    def test_check_remote_includes_published_confs_and_modules(self):
        cr_spec = importlib.util.spec_from_file_location("check_remote", ROOT / "scripts/check_remote.py")
        check_remote = importlib.util.module_from_spec(cr_spec)
        cr_spec.loader.exec_module(check_remote)
        manifest = json.loads((ROOT / "config/sources.json").read_text(encoding="utf-8"))
        paths, unexpected = check_remote.referenced_paths(
            ROOT, manifest["project_repo"], manifest["project_branch"]
        )
        self.assertEqual(unexpected, [])
        self.assertIn("dist/Shadowrocket-CN-Smart-Online.conf", paths)
        self.assertIn("modules/campus-academic-direct.module", paths)
        self.assertIn("modules/ipv6-enable.module", paths)


class ProfileTopRuleOverrideTests(unittest.TestCase):
    def test_private_top_rules_can_override_public_curated_rules_in_lite_and_group(self):
        # Private top_rules (#0) may legitimately override a public curated rule
        # (e.g. forcing github.com DIRECT for a local mirror proxy, or todesk.com PROXY)
        # in both Lite and Group profiles without raising Unreachable domain rules.
        for with_groups in (False, True):
            profile = {
                "label": "Override Test",
                "output_prefix": "Override-Host",
                "with_groups": with_groups,
                "top_rules": [
                    "DOMAIN-SUFFIX,github.com,DIRECT",
                    "DOMAIN-SUFFIX,todesk.com,PROXY",
                    "DOMAIN,dns.alidns.com,DIRECT",
                ],
            }
            with tempfile.TemporaryDirectory() as tmp:
                pfile = Path(tmp) / "profile.json"
                pfile.write_text(json.dumps(profile), encoding="utf-8")
                rendered = build.render_profile(pfile)
                self.assertEqual(len(rendered), 2)
                for out_path, content in rendered.items():
                    verify_static.validate_conf_ast(
                        out_path.name,
                        content,
                        with_groups=with_groups,
                        is_online=out_path.name.endswith("-Online.conf"),
                        is_overlay=True,
                    )

    def test_contradictory_rules_within_top_rules_itself_still_fail(self):
        profile = {
            "output_prefix": "Bad-Top",
            "with_groups": False,
            "top_rules": [
                "DOMAIN-SUFFIX,corp.example,DIRECT",
                "DOMAIN-SUFFIX,corp.example,PROXY",
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            pfile = Path(tmp) / "profile.json"
            pfile.write_text(json.dumps(profile), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unreachable domain rules"):
                build.render_profile(pfile)


class UpstreamShrinkGuardTests(unittest.TestCase):
    def test_rejects_sudden_upstream_truncation_unless_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            (data_dir / "sample.list").write_text(
                "\n".join(f"d{i}.example.com" for i in range(1000)) + "\n",
                encoding="utf-8",
            )
            truncated = ("\n".join(f"d{i}.example.com" for i in range(500)) + "\n").encode("utf-8")
            item = {"name": "sample", "min_entries": 100}
            with self.assertRaisesRegex(ValueError, r"shrank from 1000 to 500"):
                sync_upstream.check_shrink_guard([(item, truncated, "x")], data_dir)
            # Explicit --allow-shrink permits intentional upstream consolidation
            sync_upstream.check_shrink_guard(
                [(item, truncated, "x")], data_dir, allow_shrink=True
            )

    def test_rejects_below_min_entries_floor(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            tiny = b"a.example.com\nb.example.com\n"
            item = {"name": "sample", "min_entries": 50}
            with self.assertRaisesRegex(ValueError, r"min_entries=50"):
                sync_upstream.check_shrink_guard([(item, tiny, "x")], data_dir)


if __name__ == "__main__":
    unittest.main()
