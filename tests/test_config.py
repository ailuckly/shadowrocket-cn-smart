"""Comprehensive offline regression tests for Shadowrocket CN Smart v2.0."""
from __future__ import annotations

import importlib.util
import ipaddress
import json
from pathlib import Path
import re
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build", ROOT / "scripts/build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


def parse_conf(text: str):
    sections: dict[str, list[str]] = {}
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            if line in sections:
                raise AssertionError(f"Repeated section: {line}")
            current = line
            sections[current] = []
        else:
            sections[current].append(line)
    return sections


def expand_rules_locally(rule_lines: list[str], repo: str, branch: str):
    """Expand inline rules + local DOMAIN-SET / RULE-SET files into a flat matcher list."""
    raw_prefix = f"https://raw.githubusercontent.com/{repo}/{branch}/"
    expanded = []
    for line in rule_lines:
        parts = line.split(",")
        kind = parts[0]
        if kind == "DOMAIN-SET":
            url, policy = parts[1], parts[2]
            if not url.startswith(raw_prefix):
                raise AssertionError(f"Unexpected remote DOMAIN-SET URL: {url}")
            local_path = ROOT / url.removeprefix(raw_prefix)
            if not local_path.exists():
                raise AssertionError(f"Missing local DOMAIN-SET file: {local_path}")
            for entry in local_path.read_text(encoding="utf-8").splitlines():
                s = entry.strip()
                if not s or s.startswith("#"):
                    continue
                if s.startswith("."):
                    expanded.append(["DOMAIN-SUFFIX", s[1:], policy])
                else:
                    expanded.append(["DOMAIN", s, policy])
        elif kind == "RULE-SET":
            url, policy = parts[1], parts[2]
            if not url.startswith(raw_prefix):
                raise AssertionError(f"Unexpected remote RULE-SET URL: {url}")
            local_path = ROOT / url.removeprefix(raw_prefix)
            if not local_path.exists():
                raise AssertionError(f"Missing local RULE-SET file: {local_path}")
            for entry in local_path.read_text(encoding="utf-8").splitlines():
                s = entry.strip()
                if not s or s.startswith("#"):
                    continue
                ep = s.split(",")
                if ep[0] in {"IP-CIDR", "IP-CIDR6"} and ep[-1] == "no-resolve":
                    expanded.append([ep[0], ep[1], policy, "no-resolve"])
                else:
                    expanded.append([ep[0], ep[1], policy])
        else:
            expanded.append(parts)
    return expanded


GEO_CN = "CN"
GEO_NON_CN = "NON_CN"
# Rules that only decide by where the domain resolves, not by naming it.
IP_JUDGEMENT_HITS = {"GEOIP,CN", "FINAL"}


def route_domain_hit(
    expanded_rules: list[list[str]], domain: str, geo: str = GEO_NON_CN
) -> tuple[str, str]:
    """Return (policy, matched rule) for a domain request, as Shadowrocket evaluates it.

    `geo` is the simulated resolution result: GEO_CN means the domain resolves to a
    mainland China IP, so `GEOIP,CN` matches; GEO_NON_CN means it does not.
    IP rules marked no-resolve never match a domain request. An IP rule without
    no-resolve would force a lookup the simulator cannot model, so it fails loudly.
    """
    if geo not in {GEO_CN, GEO_NON_CN}:
        raise ValueError(f"Unknown geo: {geo}")
    for rule in expanded_rules:
        kind = rule[0]
        if kind == "FINAL":
            return rule[1], "FINAL"
        if kind == "DOMAIN" and domain == rule[1]:
            return rule[2], f"DOMAIN,{rule[1]}"
        if kind == "DOMAIN-SUFFIX" and (
            domain == rule[1] or domain.endswith("." + rule[1])
        ):
            return rule[2], f"DOMAIN-SUFFIX,{rule[1]}"
        if kind == "DOMAIN-KEYWORD" and rule[1] in domain:
            return rule[2], f"DOMAIN-KEYWORD,{rule[1]}"
        if kind == "GEOIP":
            if rule[1] == "CN" and geo == GEO_CN:
                return rule[2], "GEOIP,CN"
            continue
        if kind in {"IP-CIDR", "IP-CIDR6", "IP-ASN"}:
            if rule[-1] == "no-resolve":
                continue
            raise AssertionError(f"Simulator cannot resolve for {rule}")
    raise AssertionError(f"No final policy for {domain}")


def route_domain(
    expanded_rules: list[list[str]], domain: str, geo: str = GEO_NON_CN
) -> str:
    """Policy only. The default geo keeps older assertions meaning "resolves abroad"."""
    return route_domain_hit(expanded_rules, domain, geo)[0]


def route_ip(expanded_rules: list[list[str]], ip_str: str) -> str:
    ip = ipaddress.ip_address(ip_str)
    for rule in expanded_rules:
        kind = rule[0]
        if kind == "FINAL":
            return rule[1]
        if kind in {"IP-CIDR", "IP-CIDR6"} and ip in ipaddress.ip_network(rule[1]):
            return rule[2]
    return "UNMATCHED"


class ConfigV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((ROOT / "config/sources.json").read_text(encoding="utf-8"))
        cls.repo = cls.manifest["project_repo"]
        cls.branch = cls.manifest["project_branch"]
        cls.outputs = build.render_all()

        cls.configs = {}
        cls.sections = {}
        cls.expanded = {}
        for name in [
            "Shadowrocket-CN-Smart-Offline.conf",
            "Shadowrocket-CN-Smart-Group-Offline.conf",
            "Shadowrocket-CN-Smart-Online.conf",
            "Shadowrocket-CN-Smart-Group-Online.conf",
        ]:
            text = cls.outputs[ROOT / "dist" / name]
            cls.configs[name] = text
            secs = parse_conf(text)
            cls.sections[name] = secs
            cls.expanded[name] = expand_rules_locally(
                secs["[Rule]"], cls.repo, cls.branch
            )

    def test_all_generated_artifacts_are_reproducible(self):
        for path, content in self.outputs.items():
            with self.subTest(path=str(path.relative_to(ROOT))):
                self.assertTrue(path.exists(), f"Missing {path}")
                self.assertEqual(path.read_bytes(), content.encode("utf-8"))
        # No stray root .conf files
        self.assertEqual(list(ROOT.glob("*.conf")), [])

    def test_docs_and_no_private_paths(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("全局路由", readme)
        self.assertIn("配置模式", readme)
        self.assertIn("Shadowrocket-CN-Smart-Offline.conf", readme)
        self.assertIn("Shadowrocket-CN-Smart-Online.conf", readme)
        self.assertIn("Shadowrocket-CN-Smart-Group-Offline.conf", readme)
        self.assertIn("Shadowrocket-CN-Smart-Group-Online.conf", readme)
        for doc in [
            "README.md",
            "README.en.md",
            "docs/README.md",
            "docs/modules.md",
            "docs/corporate-vpn.md",
            "docs/index.html",
        ]:
            text = (ROOT / doc).read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?:/Users/|/home/)[^\s/]+/", doc)

    def test_offline_has_no_remote_dependencies_and_online_bootstraps_github(self):
        for name in [
            "Shadowrocket-CN-Smart-Offline.conf",
            "Shadowrocket-CN-Smart-Group-Offline.conf",
        ]:
            rules = self.sections[name]["[Rule]"]
            for line in rules:
                self.assertFalse(line.startswith(("RULE-SET,", "DOMAIN-SET,")), line)

        for name in [
            "Shadowrocket-CN-Smart-Online.conf",
            "Shadowrocket-CN-Smart-Group-Online.conf",
        ]:
            rules = self.sections[name]["[Rule]"]
            gh_idx = next(
                i
                for i, l in enumerate(rules)
                if l.startswith("DOMAIN-SUFFIX,githubusercontent.com,")
                and not l.endswith(",DIRECT")
            )
            first_remote = next(
                i for i, l in enumerate(rules) if l.startswith(("RULE-SET,", "DOMAIN-SET,"))
            )
            self.assertLess(
                gh_idx,
                first_remote,
                f"{name}: githubusercontent.com must appear before remote rulesets",
            )
            # Online configs stay compact for low iOS memory footprint. Key services and
            # domestic essentials are inlined on purpose; the 33k+ bulk tables stay remote.
            self.assertLess(len(rules), 850, name)

    def test_security_and_structure_across_all_editions(self):
        for name, text in self.configs.items():
            with self.subTest(config=name):
                self.assertNotRegex(
                    text,
                    r"(?i)(password|privatekey|private-key|token|ca-p12|ca-passphrase)\s*=",
                )
                secs = self.sections[name]
                expected_secs = {"[General]", "[Rule]", "[Host]"}
                if "Group" in name:
                    expected_secs.add("[Proxy Group]")
                self.assertEqual(set(secs), expected_secs)

                general = dict(line.split(" = ", 1) for line in secs["[General]"])
                self.assertEqual(general["bypass-system"], "false")
                self.assertEqual(general["dns-direct-system"], "false")
                self.assertEqual(general["dns-direct-fallback-proxy"], "false")
                self.assertEqual(general["dns-fallback-system"], "false")
                self.assertEqual(general["hijack-dns"], ":53")
                self.assertEqual(general["udp-policy-not-supported-behaviour"], "REJECT")
                self.assertEqual(general["block-quic"], "all-proxy")
                self.assertEqual(general["proxy-dns-server"], "223.5.5.5,119.29.29.29")
                # Names matched DIRECT resolve through domestic DNS only.
                for ep in general["direct-dns-server"].split(","):
                    self.assertRegex(
                        ep, r"^(https://(dns\.alidns\.com|doh\.pub)/|223\.5\.5\.5$|119\.29\.29\.29$)"
                    )
                for key in ["dns-server", "fallback-dns-server"]:
                    for ep in general[key].split(","):
                        self.assertTrue(ep.startswith("https://"), ep)
                        self.assertIn("#proxy", ep)
                        self.assertIn("no-h3", ep)
                skip = general["skip-proxy"].split(",")
                self.assertIn("100.64.0.0/10", skip)
                self.assertIn("captive.apple.com", skip)
                # Tailscale / CGNAT 组网段不能被排除出隧道，否则会被路由到物理网关
                self.assertNotIn("100.64.0.0/10", general["tun-excluded-routes"].split(","))

                expanded = self.expanded[name]
                self.assertEqual(expanded[-2], ["GEOIP", "CN", "DIRECT"])
                self.assertEqual(expanded[-1], ["FINAL", "PROXY"])
                for r in expanded:
                    if r[0] in {"IP-CIDR", "IP-CIDR6"}:
                        self.assertEqual(r[-1], "no-resolve", r)

    def test_proxy_group_integrity(self):
        for name in [
            "Shadowrocket-CN-Smart-Group-Offline.conf",
            "Shadowrocket-CN-Smart-Group-Online.conf",
        ]:
            secs = self.sections[name]
            groups = {l.split(" = ", 1)[0] for l in secs["[Proxy Group]"]}
            valid = groups | {"DIRECT", "PROXY", "REJECT"}
            for line in secs["[Proxy Group]"]:
                gname, rhs = line.split(" = ", 1)
                parts = rhs.split(",")
                if parts[0] == "select":
                    for item in parts[1:]:
                        if item.startswith("policy-select-name="):
                            self.assertIn(item.split("=", 1)[1], valid, gname)
                        else:
                            self.assertIn(item, valid, gname)
            for r in self.expanded[name]:
                pol = r[1] if r[0] == "FINAL" else r[2]
                self.assertIn(pol, valid, r)

    def test_lite_offline_and_online_routing_equivalence(self):
        samples = """
        chatgpt.com api.openai.com claude.ai gemini.google.com aistudio.google.com
        www.google.com www.google.cn gstatic.cn googleapis.cn github.com
        raw.githubusercontent.com www.youtube.com api.telegram.org www.netflix.com
        www.apple.com www.icloud.com mesu.apple.com www.microsoft.com www.bing.com.cn
        browserleaks.com dnsleaktest.com whatismyip.com bilibili.tv biliintl.com
        byteintl.net example.in.th m-team.cc empornium.me hdbits.org worldbank.org
        imf.org weather.com tawk.to api.crisp.chat origin-a.akamaihd.ne
        www.baidu.com www.taobao.com www.alipay.com www.jd.com weixin.qq.com
        www.bilibili.com www.douyin.com www.zhihu.com www.xiaohongshu.com
        www.dewu.com www.poizon.com www.volcengine.com www.larkoffice.com
        www.stepfun.com www.xpeng.com www.xiaomiev.com www.hypergryph.com
        www.kurogame.com www.steamchina.com dl.steam.clngaa.com
        courier.push.apple.com time.apple.com ocsp.apple.com
        www.icloud.com.cn p100.icloud-content.com.cn www.apple.com.cn
        iosapps.itunes.apple.com osxapps.itunes.apple.com
        amp-api-edge-lb-cn.itunes-apple.com.akadns.net
        is-ssl.mzstatic.com-cn-lb.itunes-apple.com.akadns.net
        appldnld.apple.com updates-http.cdn-apple.com mesu-china.apple.com.akadns.net
        cn-smp-paymentservices.apple.com cdn-cn.apple-mapkit.com gs-loc-cn.apple.com
        gsp4-cn.ls.apple.com gspe19-cn-ssl.ls.apple.com
        portal.azure.cn app.chinacloudapp.cn demo.chinacloudsites.cn registry.azurecr.cn
        login.b2clogin.cn login.msauth.cn files.o365files.cn app.powerbi.cn
        download.microsoft.com update.microsoft.com images-cn.ssl-images-amazon.com
        dns.alidns.com doh.pub sm2.doh.pub dot.pub captive.apple.com
        unlisted.example.cn unlisted.example aka.ms
        """.split()

        off = self.expanded["Shadowrocket-CN-Smart-Offline.conf"]
        on = self.expanded["Shadowrocket-CN-Smart-Online.conf"]
        goff = self.expanded["Shadowrocket-CN-Smart-Group-Offline.conf"]
        gon = self.expanded["Shadowrocket-CN-Smart-Group-Online.conf"]

        for d in samples:
            with self.subTest(domain=d):
                self.assertEqual(route_domain(off, d), route_domain(on, d))
                self.assertEqual(route_domain(goff, d), route_domain(gon, d))

    def test_lite_routing_accuracy(self):
        # Assumes each domain resolves abroad (route_domain's default geo). Whether
        # a domain holds when it resolves to a China IP is checked in
        # GeoipAwareRoutingTests, which also asserts which rule matched.
        off = self.expanded["Shadowrocket-CN-Smart-Offline.conf"]
        must_proxy = """
        chatgpt.com claude.ai gemini.google.com www.google.com www.google.cn
        gstatic.cn googleapis.cn github.com www.youtube.com www.netflix.com
        www.apple.com www.icloud.com mesu.apple.com www.microsoft.com www.bing.com.cn
        whatismyip.com bilibili.tv biliintl.com byteintl.net example.in.th
        m-team.cc empornium.me hdbits.org worldbank.org imf.org weather.com
        tawk.to api.crisp.chat origin-a.akamaihd.ne unlisted.example aka.ms
        """.split()
        must_direct = """
        www.baidu.com www.taobao.com www.alipay.com weixin.qq.com www.bilibili.com
        www.dewu.com www.volcengine.com www.larkoffice.com www.xpeng.com www.xiaomiev.com
        www.hypergryph.com www.kurogame.com www.steamchina.com dl.steam.clngaa.com
        courier.push.apple.com www.icloud.com.cn p100.icloud-content.com.cn
        download.windowsupdate.com au.download.windowsupdate.com officecdn.microsoft.com
        lancache.steamcontent.com
        iosapps.itunes.apple.com osxapps.itunes.apple.com cn-smp-paymentservices.apple.com
        cdn-cn.apple-mapkit.com gs-loc-cn.apple.com mesu-china.apple.com.akadns.net
        portal.azure.cn app.chinacloudapp.cn registry.azurecr.cn login.msauth.cn
        download.microsoft.com update.microsoft.com images-cn.ssl-images-amazon.com
        dns.alidns.com doh.pub sm2.doh.pub dot.pub captive.apple.com unlisted.example.cn
        """.split()
        for d in must_proxy:
            with self.subTest(proxy=d):
                self.assertEqual(route_domain(off, d), "PROXY")
        for d in must_direct:
            with self.subTest(direct=d):
                self.assertEqual(route_domain(off, d), "DIRECT")

    def test_group_routing_accuracy(self):
        goff = self.expanded["Shadowrocket-CN-Smart-Group-Offline.conf"]
        expected = {
            "gemini.google.com": "Gemini",
            "aistudio.google.com": "Gemini",
            "generativelanguage.googleapis.com": "Gemini",
            "chatgpt.com": "AI",
            "claude.ai": "AI",
            "grok.com": "AI",
            "copilot.microsoft.com": "AI",
            "apple-relay.apple.com": "AI",
            "www.youtube.com": "YouTube",
            "rr1.googlevideo.com": "YouTube",
            "www.netflix.com": "Netflix",
            "www.disneyplus.com": "Disney+",
            "www.max.com": "Max",
            "www.tiktok.com": "TikTok",
            "open.spotify.com": "Spotify",
            "api.telegram.org": "Telegram",
            "x.com": "Twitter",
            "www.instagram.com": "Facebook",
            "www.paypal.com": "PayPal",
            "www.amazon.com": "Amazon",
            "store.steampowered.com": "游戏平台",
            "lancache.steamcontent.com": "DIRECT",
            "download.windowsupdate.com": "DIRECT",
            "www.google.com": "谷歌服务",
            "gstatic.cn": "谷歌服务",
            "www.microsoft.com": "微软服务",
            "www.bing.com.cn": "微软服务",
            "www.apple.com": "苹果服务",
            "www.icloud.com": "苹果服务",
            "www.bilibili.com": "哔哩哔哩",
            "bilibili.tv": "PROXY",
            "biliintl.com": "PROXY",
            "whatismyip.com": "PROXY",
            "github.com": "GitHub",
            "raw.githubusercontent.com": "GitHub",
            "ghcr.io": "GitHub",
            "copilot-proxy.githubusercontent.com": "AI",
            "api.githubcopilot.com": "AI",
            "iosapps.itunes.apple.com": "DIRECT",
            "p100.icloud-content.com.cn": "DIRECT",
            "cn-smp-paymentservices.apple.com": "DIRECT",
            "portal.azure.cn": "DIRECT",
            "www.steamchina.com": "DIRECT",
            "www.dewu.com": "DIRECT",
        }
        for d, want in expected.items():
            with self.subTest(domain=d):
                self.assertEqual(route_domain(goff, d), want)
        ip_checks = {
            "Telegram": [
                "149.154.167.50",
                "91.105.192.10",
                "2001:67c:4e8::1",
                "2001:b28:f23d::1",
                "2a0a:f280::1",
            ],
            "PROXY": ["95.161.64.10"],
            "DIRECT": ["100.64.0.1", "192.168.1.1", "fc00::1", "fe80::1"],
        }
        for pol, ips in ip_checks.items():
            for ip_s in ips:
                with self.subTest(ip=ip_s):
                    self.assertEqual(route_ip(goff, ip_s), pol)

    def test_region_group_regex_avoids_false_matches(self):
        groups = {}
        for line in (ROOT / "config" / "proxy-groups.ini").read_text(encoding="utf-8").splitlines():
            if "policy-regex-filter=" in line:
                name, rhs = line.split(" = ", 1)
                groups[name] = re.compile(rhs.split("policy-regex-filter=", 1)[1])
        cases = {
            "美国节点": (
                ["🇺🇸 US 01", "US01", "USA-LA", "美国 02", "us-lax", "圣何塞 CN2 01", "硅谷 IEPL", "San Jose 01", "美国 大流量"],
                ["RUS 01", "AUS-Sydney", "Plus 03", "俄罗斯", "美国 官网 example.com", "美国 客服公告"],
            ),
            "香港节点": (
                ["HK01", "HKG-01", "香港 IPLC", "hk-01", "hongkong 2", "香港 01 [免流量]"],
                ["AHK-Bus", "THK 1", "香港 剩余流量：100G", "香港 套餐到期：2027-01-01", "Chongqing CN", "香港 防失联网址"],
            ),
            "新加坡节点": (["SG 01", "SGP-01", "新加坡", "sg-01", "Singapore 02"], ["MSG-02", "新加坡 最新网址", "Helsingborg SE"]),
            "日本节点": (["JP-Tokyo", "JPN-01", "日本 01", "jp-01", "Osaka BGP", "名古屋 01", "日本 0.2x流量"], ["XJPY", "日本 重置日期"]),
            "台湾节点": (["TW 01", "TWN-2", "tw-01", "高雄 01", "Kaohsiung", "台湾 [最新]"], ["ATW 1"]),
            "韩国节点": (["KR 01", "KOR-Seoul", "kr-01", "Seoul 02", "仁川 01"], ["SKR", "韩国 过期时间"]),
            "Gemini可用": (
                ["US 01", "JP-Tokyo", "JPN-02", "SGP-01", "SG-IEPL", "Taiwan 01", "KR 01", "🇺🇸 美国 02", "us-lax", "jp-01", "Singapore 02", "Chongqing CN 🇯🇵 JP", "圣何塞 01", "纽约 BGP 01", "台灣 Hinet 01", "韓國 首尔 01", "Seoul BGP"],
                ["HK 01", "HKG-01", "香港 01", "Hong Kong", "hongkong 2", "US 剩余流量 10G", "RUS 01", "hk-01 us", "Helsingborg SE", "US Traffic 50G"],
            ),
        }
        for name, pattern in groups.items():
            for label in ("HK 流量已用 10GB", "流量: 10GB/100GB", "SG 01 | 流量总计 100G",
                          "SG-Expired 2026-10-01", "US Expiry Date", "JP 已失效", "台湾 可用余额"):
                self.assertIsNone(pattern.search(label), (name, label))
        for group, (good, bad) in cases.items():
            for n in good:
                with self.subTest(group=group, node=n):
                    self.assertTrue(groups[group].search(n))
            for n in bad:
                with self.subTest(group=group, node=n):
                    self.assertFalse(groups[group].search(n))

    def test_modules_syntax_and_safety(self):
        modules_dir = ROOT / "modules"
        expected_modules = {
            "adblock-dns.module",
            "adblock-mitm.module",
            "block-httpdns.module",
            "campus-academic-direct.module",
            "corporate-vpn-template.module",
            "ipv6-enable.module",
            "tailscale-template.module",
        }
        found = {p.name for p in modules_dir.glob("*.module")}
        self.assertEqual(found, expected_modules)

        for mod in sorted(modules_dir.glob("*.module")):
            text = mod.read_text(encoding="utf-8")
            with self.subTest(module=mod.name):
                self.assertIn("#!name=", text)
                self.assertIn("#!desc=", text)
                self.assertNotRegex(
                    text, r"(?i)(password|privatekey|private-key|ca-p12|ca-passphrase)\s*="
                )
                if mod.name == "corporate-vpn-template.module":
                    doc_nets = [
                        ipaddress.ip_network("192.0.2.0/24"),
                        ipaddress.ip_network("198.51.100.0/24"),
                        ipaddress.ip_network("203.0.113.0/24"),
                        ipaddress.ip_network("10.0.0.0/8"),
                        ipaddress.ip_network("172.16.0.0/12"),
                        ipaddress.ip_network("192.168.0.0/16"),
                    ]
                    for m in re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", text):
                        addr = ipaddress.ip_address(m)
                        self.assertTrue(
                            any(addr in n for n in doc_nets),
                            f"Non-documentation IP {m} in template module",
                        )
                if mod.name == "adblock-dns.module":
                    for keep in ["jiguang.cn", "branch.io"]:
                        self.assertNotIn(f",{keep},", text)
                secs = parse_conf(text)
                if "[MITM]" in secs:
                    for line in secs["[MITM]"]:
                        if line.startswith("hostname"):
                            self.assertIn("%APPEND%", line)
                            hosts = [
                                h.strip()
                                for h in line.split("%APPEND%", 1)[1].split(",")
                                if h.strip()
                            ]
                            self.assertNotIn("*", hosts)
                            for h in hosts:
                                self.assertNotRegex(
                                    h, r"(bank|alipay|tenpay|unionpay|icbc|ccb|abchina|boc)"
                                )

    def test_profile_overlay_rendering(self):
        sample_profile = {
            "label": "Test Overlay",
            "output_dir": ".",
            "output_prefix": "Test-Host",
            "with_groups": True,
            "skip_proxy_append": ["intranet.example"],
            "tun_excluded_routes_append": ["203.0.113.10/32"],
            "always_real_ip": ["intranet.example"],
            "general_overrides": {"icmp-auto-reply": "true"},
            "top_rules": [
                "IP-CIDR,203.0.113.10/32,DIRECT,no-resolve",
                "DOMAIN,intranet.example,DIRECT",
            ],
            "hosts": {"intranet.example": "192.168.50.10"},
        }
        with tempfile.TemporaryDirectory() as tmp:
            pfile = Path(tmp) / "profile.json"
            pfile.write_text(json.dumps(sample_profile), encoding="utf-8")
            rendered = build.render_profile(pfile)
            self.assertEqual(len(rendered), 2)
            for out_path, content in rendered.items():
                secs = parse_conf(content)
                general = dict(l.split(" = ", 1) for l in secs["[General]"])
                self.assertIn("203.0.113.10/32", general["tun-excluded-routes"])
                self.assertIn("intranet.example", general["skip-proxy"])
                real_ips = general["always-real-ip"].split(",")
                self.assertIn("intranet.example", real_ips)
                self.assertIn("localhost", real_ips)
                self.assertIn("*.ts.net", real_ips)
                self.assertEqual(general["icmp-auto-reply"], "true")
                expanded = expand_rules_locally(secs["[Rule]"], self.repo, self.branch)
                self.assertEqual(route_domain(expanded, "intranet.example"), "DIRECT")
                self.assertEqual(route_ip(expanded, "203.0.113.10"), "DIRECT")
                hosts = dict(l.split(" = ", 1) for l in secs["[Host]"])
                self.assertEqual(hosts["intranet.example"], "192.168.50.10")


EDITIONS = [
    "Shadowrocket-CN-Smart-Offline.conf",
    "Shadowrocket-CN-Smart-Group-Offline.conf",
    "Shadowrocket-CN-Smart-Online.conf",
    "Shadowrocket-CN-Smart-Group-Online.conf",
]

# Overseas services that must leave through the proxy even when DNS hands back a
# China IP, so each needs a rule that names it. Only domains whose intent is
# documented belong here (services.json: "海外版 bilibili.tv/biliintl.com 走 PROXY").
MUST_PROXY_BY_NAME = ["bilibili.tv", "www.bilibili.tv", "biliintl.com", "api.biliintl.com"]

# Pulled out of the direct table on purpose and left to the resolved IP:
# direct when they resolve to China, proxied otherwise. Not to be forced to PROXY.
IP_JUDGED = ["m-team.cc", "hdbits.org", "worldbank.org", "imf.org", "weather.com"]


class GeoipAwareRoutingTests(unittest.TestCase):
    """Routing under both resolution results, checking the exit and the rule that decided it."""

    @classmethod
    def setUpClass(cls):
        manifest = json.loads((ROOT / "config/sources.json").read_text(encoding="utf-8"))
        outputs = build.render_all()
        cls.expanded = {
            name: expand_rules_locally(
                parse_conf(outputs[ROOT / "dist" / name])["[Rule]"],
                manifest["project_repo"],
                manifest["project_branch"],
            )
            for name in EDITIONS
        }

    def test_simulator_tells_geoip_apart_from_named_rules(self):
        for name, rules in self.expanded.items():
            with self.subTest(edition=name):
                self.assertEqual(
                    route_domain_hit(rules, "unlisted.example", GEO_CN),
                    ("DIRECT", "GEOIP,CN"),
                )
                self.assertEqual(
                    route_domain_hit(rules, "unlisted.example", GEO_NON_CN),
                    ("PROXY", "FINAL"),
                )
                # A named rule decides before GEOIP is ever consulted.
                for geo in (GEO_CN, GEO_NON_CN):
                    policy, hit = route_domain_hit(rules, "www.google.com", geo)
                    self.assertNotEqual(policy, "DIRECT")
                    self.assertNotIn(hit, IP_JUDGEMENT_HITS)
                    policy, hit = route_domain_hit(rules, "www.baidu.com", geo)
                    self.assertEqual(policy, "DIRECT")
                    self.assertNotIn(hit, IP_JUDGEMENT_HITS)

    def test_named_core_services_ignore_resolution(self):
        named = """
        chatgpt.com claude.ai gemini.google.com github.com www.youtube.com
        www.netflix.com api.telegram.org www.baidu.com www.taobao.com weixin.qq.com
        www.bilibili.com iosapps.itunes.apple.com portal.azure.cn dns.alidns.com
        """.split()
        for name, rules in self.expanded.items():
            for d in named:
                with self.subTest(edition=name, domain=d):
                    cn = route_domain_hit(rules, d, GEO_CN)
                    abroad = route_domain_hit(rules, d, GEO_NON_CN)
                    self.assertEqual(cn, abroad)
                    self.assertNotIn(cn[1], IP_JUDGEMENT_HITS)

    def test_ip_judged_domains_follow_resolution(self):
        for name, rules in self.expanded.items():
            for d in IP_JUDGED:
                with self.subTest(edition=name, domain=d):
                    self.assertEqual(
                        route_domain_hit(rules, d, GEO_CN), ("DIRECT", "GEOIP,CN")
                    )
                    self.assertEqual(
                        route_domain_hit(rules, d, GEO_NON_CN), ("PROXY", "FINAL")
                    )

    def test_service_entry_points_follow_their_group(self):
        """Acceptance: picking a region for a service group moves all its entry points.

        Each domain must hit that service's group in the group editions, so a user
        whose home node and service group are in different regions gets one exit.
        """
        entry_points = {
            "YouTube": ["www.youtube.com", "www.youtube-nocookie.com", "yt.be", "www.youtubekids.com",
                        "youtubei.googleapis.com", "youtube.googleapis.com", "i.ytimg.com"],
            "Facebook": ["threads.net", "www.threads.com", "connect.facebook.net", "fb.me",
                         "www.instagram.com", "web.whatsapp.com", "www.oculus.com"],
            "TikTok": ["www.tiktok.com", "api.tiktokv.us", "sf16.byteoversea.com"],
            "Amazon": ["www.amazon.com", "www.primevideo.com", "atv-ps.aiv-cdn.net"],
            "Twitter": ["x.com", "t.co", "pbs.twimg.com"],
            "Netflix": ["www.netflix.com", "occ.nflxvideo.net"],
        }
        for name in ("Shadowrocket-CN-Smart-Group-Offline.conf", "Shadowrocket-CN-Smart-Group-Online.conf"):
            rules = self.expanded[name]
            for group, domains in entry_points.items():
                for d in domains:
                    for geo in (GEO_CN, GEO_NON_CN):
                        with self.subTest(edition=name, domain=d, geo=geo):
                            policy, hit = route_domain_hit(rules, d, geo)
                            self.assertEqual(policy, group, f"{d} decided by {hit}")

    def test_overseas_services_proxy_even_on_china_ip(self):
        """Acceptance: a China IP must not send these overseas services direct."""
        for name, rules in self.expanded.items():
            for d in MUST_PROXY_BY_NAME:
                with self.subTest(edition=name, domain=d):
                    policy, hit = route_domain_hit(rules, d, GEO_CN)
                    self.assertNotIn(
                        hit, IP_JUDGEMENT_HITS, f"{d} decided by {hit}, not a named rule"
                    )
                    self.assertNotEqual(policy, "DIRECT")



# Acceptance tables: everyday services, not tied to any one kind of user.
# Overseas entries must be decided by a rule that names them and never exit DIRECT,
# whatever DNS returns and whether or not the remote lists loaded.
ACCEPT_OVERSEAS = {
    "AI": ["chatgpt.com", "api.openai.com", "claude.ai", "api.anthropic.com",
           "gemini.google.com", "www.perplexity.ai"],
    "Google": ["www.google.com", "mail.google.com", "drive.google.com",
               "accounts.google.com", "fonts.googleapis.com", "www.gstatic.com"],
    "视频": ["www.youtube.com", "i.ytimg.com", "rr1---sn-a.googlevideo.com",
             "www.netflix.com", "www.twitch.tv"],
    "社交通讯": ["twitter.com", "x.com", "pbs.twimg.com", "www.instagram.com",
                 "web.whatsapp.com", "telegram.org", "t.me", "discord.com",
                 "www.reddit.com", "www.linkedin.com"],
    "开发": ["github.com", "api.github.com", "raw.githubusercontent.com",
             "registry.npmjs.org", "pypi.org", "files.pythonhosted.org",
             "registry-1.docker.io", "ghcr.io", "gitlab.com", "proxy.golang.org"],
    "其他": ["en.wikipedia.org", "www.dropbox.com", "www.notion.so", "medium.com",
             "duckduckgo.com", "archive.org"],
}
# Domestic entries must exit DIRECT by name. 哔哩哔哩 is a group that defaults to DIRECT.
ACCEPT_DOMESTIC = [
    "www.baidu.com", "www.taobao.com", "www.tmall.com", "www.alipay.com",
    "weixin.qq.com", "www.jd.com", "www.bilibili.com", "www.douyin.com",
    "www.zhihu.com", "www.weibo.com", "mirrors.aliyun.com", "www.feishu.cn",
    "www.12306.cn", "www.icbc.com.cn",
]
DOMESTIC_GROUPS = {"哔哩哔哩"}
ONLINE_TO_OFFLINE = {
    "Shadowrocket-CN-Smart-Online.conf": "Shadowrocket-CN-Smart-Offline.conf",
    "Shadowrocket-CN-Smart-Group-Online.conf": "Shadowrocket-CN-Smart-Group-Offline.conf",
}


class ServiceAcceptanceTests(unittest.TestCase):
    """Everyday services route correctly, including when remote rule lists fail to load."""

    @classmethod
    def setUpClass(cls):
        manifest = json.loads((ROOT / "config/sources.json").read_text(encoding="utf-8"))
        outputs = build.render_all()
        cls.scenarios = {}
        for name in EDITIONS:
            rules = parse_conf(outputs[ROOT / "dist" / name])["[Rule]"]
            local = [l for l in rules if not l.startswith(("RULE-SET,", "DOMAIN-SET,"))]
            for label, lines in (("normal", rules), ("remote-missing", local)):
                cls.scenarios[(name, label)] = expand_rules_locally(
                    lines, manifest["project_repo"], manifest["project_branch"]
                )

    def test_overseas_services_are_proxied_by_name(self):
        for (name, label), rules in self.scenarios.items():
            for category, domains in ACCEPT_OVERSEAS.items():
                for domain in domains:
                    for geo in (GEO_CN, GEO_NON_CN):
                        with self.subTest(edition=name, scenario=label, category=category,
                                          domain=domain, geo=geo):
                            policy, hit = route_domain_hit(rules, domain, geo)
                            self.assertNotIn(hit, IP_JUDGEMENT_HITS)
                            self.assertNotEqual(policy, "DIRECT")

    def test_domestic_services_are_direct_by_name(self):
        for (name, label), rules in self.scenarios.items():
            for domain in ACCEPT_DOMESTIC:
                for geo in (GEO_CN, GEO_NON_CN):
                    with self.subTest(edition=name, scenario=label, domain=domain, geo=geo):
                        policy, hit = route_domain_hit(rules, domain, geo)
                        self.assertNotIn(hit, IP_JUDGEMENT_HITS)
                        self.assertIn(policy, {"DIRECT"} | DOMESTIC_GROUPS)

    def test_online_without_remote_lists_matches_offline(self):
        domains = [d for ds in ACCEPT_OVERSEAS.values() for d in ds] + ACCEPT_DOMESTIC
        for online, offline in ONLINE_TO_OFFLINE.items():
            for domain in domains:
                with self.subTest(edition=online, domain=domain):
                    self.assertEqual(
                        route_domain(self.scenarios[(online, "remote-missing")], domain, GEO_CN),
                        route_domain(self.scenarios[(offline, "normal")], domain, GEO_CN),
                    )

    def test_pinned_rules_follow_the_offline_policy(self):
        reference = [
            "DOMAIN-SUFFIX,cn.example,DIRECT",
            "DOMAIN-SUFFIX,example,PROXY",
            "DOMAIN-KEYWORD,tube,Video",
            "GEOIP,CN,DIRECT",
            "DOMAIN-SUFFIX,late.test,PROXY",
        ]
        self.assertEqual(
            build.pinned_name_rules(
                ["DOMAIN-SUFFIX,a.example", "DOMAIN,cn.example", "DOMAIN-SUFFIX,mytube.test",
                 "DOMAIN-SUFFIX,late.test", "DOMAIN-KEYWORD,example"],
                reference,
            ),
            ["DOMAIN-SUFFIX,a.example,PROXY", "DOMAIN-SUFFIX,mytube.test,Video"],
        )



LOCAL_NAMES = ["localhost", "app.localhost", "api.dev.localhost", "nas.local",
               "router.lan", "printer.home.arpa", "host.docker.internal", "svc.corp.internal"]


class LocalNetworkTests(unittest.TestCase):
    """Local and private names stay on the local network in every edition."""

    @classmethod
    def setUpClass(cls):
        manifest = json.loads((ROOT / "config/sources.json").read_text(encoding="utf-8"))
        outputs = build.render_all()
        cls.sections = {name: parse_conf(outputs[ROOT / "dist" / name]) for name in EDITIONS}
        cls.expanded = {
            name: expand_rules_locally(
                secs["[Rule]"], manifest["project_repo"], manifest["project_branch"]
            )
            for name, secs in cls.sections.items()
        }

    def test_local_names_route_direct_first(self):
        for name, rules in self.expanded.items():
            for domain in LOCAL_NAMES:
                for geo in (GEO_CN, GEO_NON_CN):
                    with self.subTest(edition=name, domain=domain, geo=geo):
                        self.assertEqual(route_domain_hit(rules, domain, geo)[0], "DIRECT")

    def test_local_names_skip_proxy_and_resolve_locally(self):
        for name, secs in self.sections.items():
            with self.subTest(edition=name):
                general = dict(line.split(" = ", 1) for line in secs["[General]"])
                skip = general["skip-proxy"].split(",")
                for entry in ["localhost", "*.localhost", "*.local", "*.lan",
                              "*.home.arpa", "*.internal"]:
                    self.assertIn(entry, skip)
                host = dict(line.split(" = ", 1) for line in secs["[Host]"])
                self.assertEqual(host["localhost"], "127.0.0.1")
                self.assertEqual(host["*.localhost"], "127.0.0.1")
                for suffix in ["*.local", "*.lan", "*.home.arpa", "*.internal"]:
                    self.assertEqual(host[suffix], "server:system")


if __name__ == "__main__":
    unittest.main()
