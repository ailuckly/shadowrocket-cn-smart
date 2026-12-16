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
        self.assertEqual(stats["modules"], 7)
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


class UpgradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outputs = build.render_all()
        manifest = json.loads((ROOT / "config/sources.json").read_text())
        cls.source = (manifest["project_repo"], manifest["project_branch"])
        cls.rules = {
            path.name: verify_static.parse_sections(
                text, allowed_sections=verify_static.VALID_CONF_SECTIONS, label=path.name
            )["[Rule]"]
            for path, text in cls.outputs.items() if path.suffix == ".conf"
        }

    def router(self, rules, outputs=None):
        expanded = verify_static.expand_edition_rules(
            rules, self.outputs if outputs is None else outputs, *self.source
        )
        return verify_static.IndexedRouter(expanded, "upgrade")

    def test_historical_rules_with_current_remote_tables(self):
        # Frozen [Rule] sections from git show <ref>:dist/<filename>, without
        # comments. New [Host] entries and early exceptions need a full refresh.
        needs_refresh = {
            "blzddist1-a.akamaihd.net", "cn.download.nvidia.com",
            "detectportal.firefox.com", "ipv6.msftconnecttest.com", "router.asus.com",
            "oscdn.apple.com", "osrecovery.apple.com", "swcdn.apple.com",
            "swdist.apple.com", "swdownload.apple.com", "swscan.apple.com",
        }
        current = self.router(self.rules["Shadowrocket-CN-Smart-Offline.conf"])
        for ref in ("v2.0.0", "4934ea1"):
            for edition in ("Online", "Group-Online"):
                fixture = ROOT / "tests/fixtures" / f"{ref}-{edition}.rules"
                legacy = self.router([l for l in fixture.read_text().splitlines() if not l.startswith("#")])
                differences = set()
                for name in set(current.exact) | set(current.suffix):
                    want, _ = current.route_domain(name, is_cn_ip=False)
                    got, matched = legacy.route_domain(name, is_cn_ip=False)
                    self.assertTrue(matched, (fixture, name))
                    if (want == "DIRECT") != (got in {"DIRECT", "哔哩哔哩"}):
                        self.assertEqual(want, "DIRECT", (fixture, name))
                        differences.add(name)
                self.assertFalse(differences - needs_refresh, (fixture, differences - needs_refresh))

    def test_stale_direct_table_and_missing_github_list(self):
        # Simulate an older cached direct table containing international services.
        stale = self.outputs.copy()
        stale[ROOT / "rules/direct-domains.txt"] += ".coze.email\n.ip.la\n.trae.guru\n.qwen.ai\n.trip.com\n"
        for name, rules in self.rules.items():
            if "Online" not in name:
                continue
            router = self.router([r for r in rules if "/github.list," not in r], stale)
            for host in ("coze.email", "ip.la", "trae.guru", "chat.qwen.ai", "trip.com", "github.com"):
                got, named = router.route_domain(host, is_cn_ip=True)
                self.assertTrue(named and got in {"AI", "PROXY", "GitHub"}, (name, host, got))

    def test_remote_service_update_precedes_proxy_fallback(self):
        host = "gitlab-assets.oss-cn-hongkong.aliyuncs.com"
        updated = self.outputs.copy()
        updated[ROOT / "rules/services/github.list"] += f"\nDOMAIN,{host}\n"
        for edition, expected in (("Online", "PROXY"), ("Group-Online", "GitHub")):
            rules = self.rules[f"Shadowrocket-CN-Smart-{edition}.conf"]
            fallback = rules.index(f"DOMAIN,{host},PROXY")
            proxy = next(i for i, r in enumerate(rules) if "/proxy-domains.txt," in r)
            direct = next(i for i, r in enumerate(rules) if "/direct-domains.txt," in r)
            self.assertLess(fallback, proxy)
            self.assertLess(proxy, direct)
            self.assertFalse(any(r.startswith("RULE-SET,") for r in rules[fallback:]))
            route = self.router(rules, updated).route_domain(host, is_cn_ip=True)
            self.assertEqual(route, (expected, True))
            missing = [r for r in rules if not r.startswith("RULE-SET,") and "/proxy-domains.txt," not in r]
            self.assertEqual(self.router(missing).route_domain(host, is_cn_ip=True), ("PROXY", True))

    def test_gemini_region_choices_and_default(self):
        for edition in ("Group-Online", "Group-Offline"):
            conf = self.outputs[ROOT / f"dist/Shadowrocket-CN-Smart-{edition}.conf"]
            self.assertIn(
                "Gemini = select,Gemini可用,PROXY,自动选择,美国节点,新加坡节点,日本节点,"
                "台湾节点,韩国节点,policy-select-name=PROXY", conf.splitlines()
            )

    def test_every_inline_target_and_child_probed(self):
        corpus = set(verify_static.collect_exhaustive_domain_corpus(ROOT, self.outputs))
        for rules in self.rules.values():
            for _, host in build._domain_rules(rules):
                self.assertIn(host, corpus)
                self.assertIn("probe." + host, corpus)

    def test_new_remote_exception_is_pinned_without_matching_unrelated_names(self):
        proxy = ["DOMAIN-SUFFIX,global.example.org,PROXY", "DOMAIN,only.example.net,PROXY",
                 "DOMAIN,otherexample.org,PROXY"]
        sets = {"DIRECT": ["DOMAIN-SUFFIX,example.org,DIRECT"], "PROXY": proxy}
        self.assertEqual(build.proxy_exceptions(sets, ["DOMAIN-SUFFIX,example.net,DIRECT"]), proxy[:2])

    def test_ip_collisions_and_overrides(self):
        for net in ("192.0.2.0/24", "2001:db8::/48"):
            kind = "IP-CIDR6" if ":" in net else "IP-CIDR"
            first = f"{kind},{net},DIRECT,no-resolve"
            second = f"{kind},{net.upper()},PROXY,no-resolve"
            with self.assertRaisesRegex(ValueError, "Conflicting IP rules"):
                build.collapse_duplicate_targets([first, second], allow_cross_policy_drop=True)
            self.assertEqual(build.collapse_duplicate_targets([first, first]), [first])
            self.assertEqual(build.collapse_duplicate_targets(
                [first, second], authoritative_ip_rules={first}
            ), [first])

    def test_broad_ip_rule_only_shadows_later_subnets_of_same_family(self):
        for kind, parent, subnet in (("IP-CIDR", "10.0.0.0/8", "10.20.0.0/16"),
                                     ("IP-CIDR6", "2001:db8::/32", "2001:db8:1::/48")):
            broad = f"{kind},{parent},DIRECT,no-resolve"
            narrow = f"{kind},{subnet},PROXY,no-resolve"
            with self.assertRaisesRegex(ValueError, "Conflicting IP rules"):
                build.collapse_duplicate_targets([broad, narrow], allow_cross_policy_drop=True)
            self.assertEqual(build.collapse_duplicate_targets([narrow, broad]), [narrow, broad])
            self.assertEqual(build.collapse_duplicate_targets(
                [broad, narrow.replace("PROXY", "DIRECT")]
            ), [broad])
            self.assertEqual(build.collapse_duplicate_targets(
                [broad, narrow], authoritative_ip_rules={broad}
            ), [broad])
        mixed = ["IP-CIDR,0.0.0.0/0,DIRECT,no-resolve", "IP-CIDR6,::/0,PROXY,no-resolve"]
        self.assertEqual(build.collapse_duplicate_targets(mixed), mixed)

    def test_module_host_targets_and_wildcards(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mod = root / "modules/test.module"
            mod.parent.mkdir()
            header = "#!name=Test\n#!desc=Test\n#!author=Test\n[Host]\n"
            mod.write_text(header + "host.example = 192.0.2.1\nv6.example = 2001:db8::1\n"
                           "*.tailnet.example = server:system\n*.dns.example = server:100.100.100.100\n"
                           "*.dns6.example = server:2001:db8::2\n")
            self.assertEqual(verify_static.validate_modules(root), 1)
            for line in ("+.example.com = server:system", "*.*.example = 192.0.2.1",
                         "host.example = server:", "host.example = dns:system", "host.example = ",
                         "host.example = 300.0.0.1", "host.example = server:not-an-ip"):
                mod.write_text(header + line + "\n")
                with self.subTest(line=line), self.assertRaisesRegex(ValueError, r"\[Host\]"):
                    verify_static.validate_modules(root)

    def test_tailscale_template_is_scoped(self):
        text = (ROOT / "modules/tailscale-template.module").read_text()
        suffix = "example-name.ts.net"
        secs = verify_static.parse_sections(
            text.replace("tailnet.example", suffix),
            allowed_sections=verify_static.VALID_MODULE_SECTIONS, label="tailscale"
        )
        self.assertIn(f"*.{suffix} = server:system", secs["[Host]"])
        self.assertIn(f"always-real-ip = %APPEND% *.{suffix}", secs["[General]"])
        r = self.router(secs["[Rule]"] + self.rules["Shadowrocket-CN-Smart-Offline.conf"])
        self.assertEqual(r.route_domain("host." + suffix, is_cn_ip=False), ("DIRECT", True))
        self.assertEqual(r.route_domain("unrelated.ts.net", is_cn_ip=True), ("PROXY", True))

    def test_readme_imports_point_to_the_recommended_public_profile(self):
        repo, branch = self.source
        url = f"https://raw.githubusercontent.com/{repo}/{branch}/dist/Shadowrocket-CN-Smart-Online.conf"
        for path in ("README.md", "README.en.md", "docs/README.md"):
            text = (ROOT / path).read_text()
            self.assertIn("\n" + url + "\n", text)
            self.assertNotIn("This " + url, text)
            self.assertIn("shadowrocket://config/add/" + url, text)
            self.assertNotIn("shadowrocket://add/", text)
            self.assertIn("images/import-online.png", text)
        self.assertIn('href="shadowrocket://config/add/' + url + '"', (ROOT / "docs/index.html").read_text())
        self.assertTrue((ROOT / "docs/images/import-online.png").read_bytes().startswith(b"\x89PNG"))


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
