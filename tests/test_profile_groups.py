"""Profile overlay: private proxy groups and PROXY policy rewrite."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build", ROOT / "scripts/build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

GROUPS = [
    "线路切换 = select,自动故障转移,PROXY",
    "自动故障转移 = fallback,Node-A,Node-B,url=http://www.gstatic.com/generate_204,interval=300,timeout=5",
]


def sections(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            current = line
            out[current] = []
        else:
            out[current].append(line)
    return out


def render(profile: dict) -> dict[Path, str]:
    with tempfile.TemporaryDirectory() as tmp:
        pfile = Path(tmp) / "profile.json"
        pfile.write_text(json.dumps(profile), encoding="utf-8")
        return build.render_profile(pfile)


class ProfileGroupTests(unittest.TestCase):
    def test_rule_policy_rewrite_handles_logical_and_final(self):
        lines = [
            "# comment,PROXY",
            "DOMAIN-SUFFIX,example.com,PROXY",
            "IP-CIDR,1.2.3.4/32,PROXY,no-resolve",
            "AND,((DOMAIN,a.com),(DST-PORT,443)),PROXY",
            "DOMAIN,b.com,DIRECT",
            "RULE-SET,https://x/y.list,AI",
            "FINAL,PROXY",
        ]
        got = build.rewrite_rule_policies(lines, {"PROXY": "G"})
        self.assertEqual(
            got,
            [
                "# comment,PROXY",
                "DOMAIN-SUFFIX,example.com,G",
                "IP-CIDR,1.2.3.4/32,G,no-resolve",
                "AND,((DOMAIN,a.com),(DST-PORT,443)),G",
                "DOMAIN,b.com,DIRECT",
                "RULE-SET,https://x/y.list,AI",
                "FINAL,G",
            ],
        )

    def test_profile_prepends_groups_and_redirects_proxy(self):
        rendered = render(
            {
                "output_prefix": "Test-Host",
                "with_groups": True,
                "proxy_groups_prepend": GROUPS,
                "policy_rewrite": {"PROXY": "线路切换"},
            }
        )
        self.assertEqual(len(rendered), 2)
        for content in rendered.values():
            secs = sections(content)
            groups = secs["[Proxy Group]"]
            self.assertEqual(groups[:2], GROUPS)  # private groups first, untouched
            names = {g.split(" = ", 1)[0] for g in groups}
            for g in groups[2:]:
                tokens = g.split(" = ", 1)[1].split(",")
                self.assertNotIn("PROXY", tokens, g)
                self.assertNotIn("policy-select-name=PROXY", tokens, g)
            for rule in secs["[Rule]"]:
                parts = build._split_top_level(rule)
                policy = parts[1] if parts[0] == "FINAL" else parts[2]
                self.assertNotEqual(policy, "PROXY", rule)
                self.assertTrue(
                    policy in names or policy in {"DIRECT", "REJECT"}, rule
                )
            self.assertIn("FINAL,线路切换", secs["[Rule]"])

    def test_rewrite_to_undefined_group_is_rejected(self):
        with self.assertRaises(ValueError):
            render({"with_groups": True, "policy_rewrite": {"PROXY": "Nope"}})

    def test_group_loop_after_rewrite_is_rejected(self):
        with self.assertRaises(ValueError) as ctx:
            render(
                {
                    "with_groups": True,
                    "proxy_groups_prepend": ["私有出口 = select,AI,DIRECT"],
                    "policy_rewrite": {"PROXY": "私有出口"},
                }
            )
        message = str(ctx.exception)
        self.assertIn("Proxy group loop", message)
        self.assertIn("私有出口", message)
        self.assertIn("AI", message)

    def test_public_groups_have_no_loop(self):
        text = (ROOT / "config" / "proxy-groups.ini").read_text(encoding="utf-8")
        build.check_group_cycles(text)
        with self.assertRaises(ValueError):
            build.check_group_cycles("[Proxy Group]\nA = select,B,DIRECT\nB = select,C\nC = select,A")

    def test_overlay_cannot_target_published_files(self):
        for output_dir, prefix in [
            (str(ROOT / "dist"), "Shadowrocket-CN-Smart-Group"),
            (str(ROOT / "rules"), "Leak"),
            (str(ROOT), "Shadowrocket-CN-Smart-Host"),
        ]:
            with self.subTest(output_dir=output_dir):
                with self.assertRaises(ValueError) as ctx:
                    render({"output_dir": output_dir, "output_prefix": prefix})
                self.assertIn("inside the repository", str(ctx.exception))

    def test_overlay_may_target_ignored_folder_or_outside_repo(self):
        inside = render({"output_dir": str(ROOT / "host-conf"), "output_prefix": "T"})
        self.assertTrue(all(p.parent == (ROOT / "host-conf").resolve() for p in inside))
        outside = render({"output_prefix": "T"})  # temp dir outside the repo
        self.assertEqual(len(outside), 2)

    def test_profile_without_new_keys_is_unchanged(self):
        base = {"output_prefix": "Test-Host", "with_groups": True}
        a = render(base)
        b = render({**base, "proxy_groups_prepend": [], "policy_rewrite": {}})
        self.assertEqual(list(a.values()), list(b.values()))


if __name__ == "__main__":
    unittest.main()
