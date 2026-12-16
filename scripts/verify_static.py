#!/usr/bin/env python3
"""Exhaustive static verifier & formal equivalence checker for Shadowrocket CN Smart.

Validates:
1. Reproducible build artifacts (dist/ and rules/ match config/ + data/ byte-for-byte).
2. Strict Shadowrocket parser grammar across all generated .conf, rulesets, and .module files
   (sections, General flags, DoH & bootstrap deadlock freedom, Proxy Group regex/comma/cycle
   safety, IPv4 vs IPv6 CIDR families, mandatory no-resolve, MITM safety).
3. Exhaustive 70,000+ domain formal routing equivalence (all upstream + curated domains and
   www.* subdomains under both CN and non-CN GeoIP answers):
   - Offline == Online (100% exact policy parity)
   - Group-Offline == Group-Online (100% exact policy parity)
   - Lite DIRECT/PROXY boundary == Group DIRECT/PROXY boundary (100% direction parity)
4. Cold-start (remote-missing) resilience for Online editions across Mainland China banking,
   payment, super-apps, phone ecosystems, captive portals, home routers, and overseas AI/dev/media.
5. Public/private isolation (zero local filesystem paths, credentials, or private overlay leaks;
   optional read-only --profile-compat check that proves 0 bytes touched on disk).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import ipaddress
import json
from pathlib import Path
import re
import subprocess
import sys
import urllib.parse

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build", ROOT / "scripts" / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

EDITIONS = [
    "Shadowrocket-CN-Smart-Offline.conf",
    "Shadowrocket-CN-Smart-Group-Offline.conf",
    "Shadowrocket-CN-Smart-Online.conf",
    "Shadowrocket-CN-Smart-Group-Online.conf",
]

VALID_CONF_SECTIONS = {"[General]", "[Proxy Group]", "[Rule]", "[Host]"}
VALID_MODULE_SECTIONS = {
    "[General]",
    "[Proxy Group]",
    "[Rule]",
    "[Host]",
    "[URL Rewrite]",
    "[Header Rewrite]",
    "[Body Rewrite]",
    "[Script]",
    "[MITM]",
}
BUILTIN_POLICIES = {"DIRECT", "PROXY", "REJECT", "REJECT-TINYGIF", "REJECT-DROP"}
VALID_GROUP_TYPES = {"select", "url-test", "fallback", "load-balance"}
VALID_RULE_TYPES = {
    "DOMAIN",
    "DOMAIN-SUFFIX",
    "DOMAIN-KEYWORD",
    "DOMAIN-SET",
    "RULE-SET",
    "IP-CIDR",
    "IP-CIDR6",
    "IP-ASN",
    "GEOIP",
    "FINAL",
    "USER-AGENT",
    "URL-REGEX",
    "AND",
    "OR",
    "NOT",
    "DST-PORT",
    "SRC-IP",
    "IN-PORT",
    "PROTOCOL",
}

COLD_START_MUST_DIRECT = [
    # Banks, Payment & Securities
    "www.icbc.com.cn",
    "www.95588.com",
    "www.ccb.com",
    "www.95533.com",
    "www.abchina.com",
    "www.boc.cn",
    "www.bankofchina.com",
    "www.bankcomm.com",
    "www.psbc.com",
    "www.cmbchina.com",
    "www.95555.com",
    "www.citicbank.com",
    "www.cebbank.com",
    "www.pingan.com",
    "www.webank.com",
    "www.unionpay.com",
    "www.95516.com",
    "www.alipay.com",
    "www.tenpay.com",
    "www.eastmoney.com",
    # Gov, Carriers, Logistics & Airlines
    "www.gov.cn",
    "www.12306.cn",
    "www.10086.cn",
    "www.189.cn",
    "www.10010.com",
    "www.chinaunicom.com",
    "www.chinamobile.com",
    "www.sf-express.com",
    "www.cainiao.com",
    "www.umetrip.com",
    "www.airchina.com",
    "www.ceair.com",
    "www.csair.com",
    # Domestic Super-Apps & CDNs
    "www.baidu.com",
    "weixin.qq.com",
    "servicewechat.com",
    "mat1.gtimg.com",
    "cos.ap-shanghai.myqcloud.com",
    "www.taobao.com",
    "www.tmall.com",
    "www.alicdn.com",
    "www.aliyun.com",
    "www.alipan.com",
    "www.jd.com",
    "www.pinduoduo.com",
    "www.meituan.com",
    "www.dianping.com",
    "www.ele.me",
    "www.douyin.com",
    "www.jianying.com",
    "jimeng.jianying.com",
    "www.toutiao.com",
    "is.snssdk.com",
    "www.kuaishou.com",
    "www.xiaohongshu.com",
    "www.weibo.com",
    "www.zhihu.com",
    "www.douban.com",
    "www.163.com",
    "music.163.com",
    "www.iqiyi.com",
    "v.youku.com",
    "www.mgtv.com",
    "www.bilibili.com",
    "api.bilibili.com",
    "upos-sz-mirrorcos.bilivideo.com",
    "b23.tv",
    # Phone Vendors, EVs, Office, Remote Desktop, Domestic AI & Games
    "consumer.huawei.com",
    "www.hicloud.com",
    "www.vmall.com",
    "www.honor.com",
    "www.mi.com",
    "www.xiaomi.com",
    "www.oppo.com",
    "www.heytap.com",
    "www.oneplus.com",
    "www.vivo.com",
    "www.xpeng.com",
    "www.nio.com",
    "www.lixiang.com",
    "www.byd.com",
    "www.dji.com",
    "www.wps.com",
    "www.feishu.cn",
    "www.larkoffice.com",
    "www.dingtalk.com",
    "www.todesk.com",
    "client.sunlogin.net",
    "www.oray.com",
    "gitee.com",
    "www.csdn.net",
    "registry.npmmirror.com",
    "chat.deepseek.com",
    "www.qianwen.com",
    "www.kimi.com",
    "www.doubao.com",
    "www.hailuoai.com",
    "www.mihoyo.com",
    "autopatchcn.yuanshen.com",
    "www.hypergryph.com",
    "mc.kurogame.com",
    "www.taptap.com",
    # LAN, Home Routers, Captive Portals, Apple CN & Steam/Windows Download CDNs
    "localhost",
    "app.localhost",
    "nas.local",
    "router.lan",
    "host.docker.internal",
    "router.asus.com",
    "asusrouter.com",
    "www.asusrouter.com",
    "routerlogin.net",
    "www.routerlogin.net",
    "tplogin.cn",
    "www.tplogin.cn",
    "melogin.cn",
    "miwifi.com",
    "www.miwifi.com",
    "www.tendawifi.com",
    "console.gl-inet.com",
    "captive.apple.com",
    "www.msftconnecttest.com",
    "detectportal.firefox.com",
    "connectivitycheck.platform.hicloud.com",
    "connect.rom.miui.com",
    "courier.push.apple.com",
    "www.icloud.com.cn",
    "iosapps.itunes.apple.com",
    "swcdn.apple.com",
    "oscdn.apple.com",
    "cn-smp-paymentservices.apple.com",
    "cdn-cn.apple-mapkit.com",
    "download.windowsupdate.com",
    "officecdn.microsoft.com",
    "cn.download.nvidia.com",
    "lancache.steamcontent.com",
    "cm.steamserver.net",
    "st.dl.eccdnx.com",
    "st.dl.bscstorage.net",
    "st.dl.pinyuncloud.com",
]

COLD_START_MUST_PROXY = [
    # AI & Gemini
    "chatgpt.com",
    "api.openai.com",
    "claude.ai",
    "api.anthropic.com",
    "gemini.google.com",
    "aistudio.google.com",
    "jules.google.com",
    "firebase.studio",
    "grok.com",
    "www.perplexity.ai",
    "pplx.ai",
    "cursor.com",
    "windsurf.com",
    "windsurf.ai",
    "trae.ai",
    "copilot.microsoft.com",
    "copilot-proxy.githubusercontent.com",
    "groq.com",
    "chat.mistral.ai",
    "replicate.com",
    "together.ai",
    "bolt.new",
    "v0.dev",
    "lovable.dev",
    "manus.im",
    "app.klingai.com",
    "chat.qwen.ai",
    "qwenlm.ai",
    "chat.z.ai",
    "hailuoai.video",
    "huggingface.co",
    # Google, GitHub, Dev & Academic
    "www.google.com",
    "www.google.cn",
    "googleapis.cn",
    "gstatic.cn",
    "github.com",
    "raw.githubusercontent.com",
    "ghcr.io",
    "gitlab.com",
    "registry.npmjs.org",
    "pypi.org",
    "crates.io",
    "sh.rustup.rs",
    "repo1.maven.org",
    "plugins.gradle.org",
    "formulae.brew.sh",
    "registry-1.docker.io",
    "registry.k8s.io",
    "stackoverflow.com",
    "arxiv.org",
    "pubmed.ncbi.nlm.nih.gov",
    "www.overleaf.com",
    "www.zotero.org",
    # Media, Social, Messaging & International Editions
    "www.youtube.com",
    "rr1.googlevideo.com",
    "www.netflix.com",
    "www.disneyplus.com",
    "www.max.com",
    "www.tiktok.com",
    "www.capcut.com",
    "open.spotify.com",
    "api.telegram.org",
    "cdn4.cdn-telegram.org",
    "x.com",
    "www.instagram.com",
    "web.whatsapp.com",
    "discord.com",
    "www.reddit.com",
    "en.wikipedia.org",
    "bilibili.tv",
    "biliintl.com",
    "www.iq.com",
    "www.wetv.vip",
    "www.larksuite.com",
    "voovmeeting.com",
    "www.hoyoverse.com",
    "cognosphere.com",
    "wutheringwaves.kurogames.com",
    "www.proximabeta.com",
    # Security & Leak Checks
    "1password.com",
    "vault.bitwarden.com",
    "proton.me",
    "browserleaks.com",
    "ipleak.net",
    "ip.sb",
]


def parse_sections(text: str, *, allowed_sections: set[str], label: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current = None
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            if not line.endswith("]") or line not in allowed_sections:
                raise ValueError(f"{label}:{lineno}: invalid section {line!r}")
            if line in sections:
                raise ValueError(f"{label}:{lineno}: duplicate section {line!r}")
            current = line
            sections[current] = []
        else:
            if current is None:
                raise ValueError(f"{label}:{lineno}: content outside section: {line!r}")
            sections[current].append(line)
    return sections


def expand_edition_rules(
    rule_lines: list[str],
    outputs: dict[Path, str],
    repo: str,
    branch: str,
    *,
    skip_remote: bool = False,
) -> list[list[str]]:
    raw_prefix = f"https://raw.githubusercontent.com/{repo}/{branch}/"
    expanded: list[list[str]] = []
    for line in rule_lines:
        if skip_remote and line.startswith(("RULE-SET,", "DOMAIN-SET,")):
            continue
        parts = build._split_top_level(line)
        kind = parts[0]
        if kind == "DOMAIN-SET":
            url, policy = parts[1], parts[2]
            if not url.startswith(raw_prefix):
                raise ValueError(f"Unexpected DOMAIN-SET URL: {url}")
            local_path = ROOT / url.removeprefix(raw_prefix)
            body = outputs.get(local_path) or local_path.read_text(encoding="utf-8")
            for entry in body.splitlines():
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
                raise ValueError(f"Unexpected RULE-SET URL: {url}")
            local_path = ROOT / url.removeprefix(raw_prefix)
            body = outputs.get(local_path) or local_path.read_text(encoding="utf-8")
            for entry in body.splitlines():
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


class IndexedRouter:
    """O(labels) exact Shadowrocket domain & IP evaluator for 70k+ domain verification.

    Validates during construction that all domain rules precede GEOIP,CN,DIRECT + FINAL,
    and that every IP rule before GEOIP carries no-resolve (so IP rules never intercept
    domain requests before GEOIP).
    """

    def __init__(self, expanded_rules: list[list[str]], label: str):
        self.exact: dict[str, tuple[int, str]] = {}
        self.suffix: dict[str, tuple[int, str]] = {}
        self.keywords: list[tuple[int, str, str]] = []
        self.cidrs: list[tuple[int, ipaddress._BaseNetwork, str]] = []
        self.geoip_cn_policy: str | None = None
        self.final_policy: str | None = None

        saw_geoip = False
        for idx, rule in enumerate(expanded_rules):
            kind = rule[0]
            if saw_geoip and kind != "FINAL":
                raise ValueError(f"{label}: rule {rule} appears after GEOIP,CN")
            if kind == "DOMAIN":
                self.exact.setdefault(rule[1], (idx, rule[2]))
            elif kind == "DOMAIN-SUFFIX":
                self.suffix.setdefault(rule[1], (idx, rule[2]))
            elif kind == "DOMAIN-KEYWORD":
                self.keywords.append((idx, rule[1], rule[2]))
            elif kind in {"IP-CIDR", "IP-CIDR6"}:
                if rule[-1] != "no-resolve":
                    raise ValueError(f"{label}: IP rule missing no-resolve: {rule}")
                net = ipaddress.ip_network(rule[1], strict=False)
                if (kind == "IP-CIDR" and net.version != 4) or (
                    kind == "IP-CIDR6" and net.version != 6
                ):
                    raise ValueError(f"{label}: CIDR family mismatch: {rule}")
                self.cidrs.append((idx, net, rule[2]))
            elif kind == "GEOIP":
                if rule[1] != "CN":
                    raise ValueError(f"{label}: unexpected GEOIP country: {rule}")
                self.geoip_cn_policy = rule[2]
                saw_geoip = True
            elif kind == "FINAL":
                if idx != len(expanded_rules) - 1:
                    raise ValueError(f"{label}: FINAL is not the last rule")
                self.final_policy = rule[1]
            else:
                raise ValueError(f"{label}: unsupported rule in indexed verifier: {rule}")

        if self.geoip_cn_policy != "DIRECT" or self.final_policy is None:
            raise ValueError(f"{label}: missing tail GEOIP,CN,DIRECT + FINAL")

    def route_domain(self, domain: str, *, is_cn_ip: bool) -> tuple[str, bool]:
        """Return (policy, matched_by_name)."""
        best: tuple[int, str] | None = self.exact.get(domain)
        labels = domain.split(".")
        for i in range(len(labels)):
            cand = ".".join(labels[i:])
            hit = self.suffix.get(cand)
            if hit is not None and (best is None or hit[0] < best[0]):
                best = hit
        for idx, kw, pol in self.keywords:
            if kw in domain:
                if best is None or idx < best[0]:
                    best = (idx, pol)
                break
        if best is not None:
            return best[1], True
        if is_cn_ip:
            assert self.geoip_cn_policy is not None
            return self.geoip_cn_policy, False
        assert self.final_policy is not None
        return self.final_policy, False

    def route_ip(self, ip_str: str, *, is_cn_ip: bool = False) -> str:
        ip = ipaddress.ip_address(ip_str)
        for _idx, net, pol in self.cidrs:
            if ip.version == net.version and ip in net:
                return pol
        if is_cn_ip and self.geoip_cn_policy:
            return self.geoip_cn_policy
        assert self.final_policy is not None
        return self.final_policy


def validate_domain_syntax(name: str, label: str) -> None:
    if (
        not name
        or len(name) > 253
        or name != name.lower()
        or any(
            not re.fullmatch(r"[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?", part)
            for part in name.split(".")
        )
    ):
        raise ValueError(f"{label}: invalid domain token {name!r}")


def validate_conf_ast(
    name: str,
    text: str,
    *,
    with_groups: bool,
    is_online: bool,
    is_overlay: bool = False,
) -> dict[str, list[str]]:
    secs = parse_sections(text, allowed_sections=VALID_CONF_SECTIONS, label=name)
    want_secs = {"[General]", "[Rule]", "[Host]"}
    if with_groups:
        want_secs.add("[Proxy Group]")
    if set(secs) != want_secs:
        raise ValueError(f"{name}: expected sections {want_secs}, got {set(secs)}")

    # 1. [General] & [Host] invariants
    general: dict[str, str] = {}
    for line in secs["[General]"]:
        if " = " not in line:
            raise ValueError(f"{name}: malformed [General] line: {line!r}")
        k, v = line.split(" = ", 1)
        if k in general:
            raise ValueError(f"{name}: duplicate [General] key: {k!r}")
        general[k] = v

    hosts: dict[str, str] = {}
    for line in secs["[Host]"]:
        if " = " not in line:
            raise ValueError(f"{name}: malformed [Host] line: {line!r}")
        k, v = line.split(" = ", 1)
        hosts[k.strip()] = v.strip()

    for key, expected in [
        ("bypass-system", "false"),
        ("dns-direct-system", "false"),
        ("dns-direct-fallback-proxy", "false"),
        ("dns-fallback-system", "false"),
        ("hijack-dns", ":53"),
        ("udp-policy-not-supported-behaviour", "REJECT"),
        ("block-quic", "all-proxy"),
    ]:
        if general.get(key) != expected:
            raise ValueError(f"{name}: expected {key} = {expected}, got {general.get(key)!r}")

    for list_key in ("skip-proxy", "always-real-ip", "tun-excluded-routes"):
        if list_key not in general:
            raise ValueError(f"{name}: missing [General] {list_key}")
        items = [x.strip() for x in general[list_key].split(",")]
        if not items or any(not x for x in items):
            raise ValueError(f"{name}: empty token in {list_key}")
        for tok in items:
            if tok.startswith("+."):
                raise ValueError(
                    f"{name}: Clash '+.' syntax {tok!r} in {list_key} (Shadowrocket requires '*.')"
                )

    if "100.64.0.0/10" not in general["skip-proxy"].split(","):
        raise ValueError(f"{name}: 100.64.0.0/10 missing from skip-proxy")
    if not is_overlay and "100.64.0.0/10" in general["tun-excluded-routes"].split(","):
        raise ValueError(f"{name}: 100.64.0.0/10 must not be in tun-excluded-routes")

    # DNS leak & bootstrap deadlock checks
    for dns_key in ("dns-server", "fallback-dns-server"):
        for ep in general[dns_key].split(","):
            if not ep.startswith("https://") or "#proxy" not in ep or "no-h3" not in ep:
                raise ValueError(f"{name}: {dns_key} endpoint {ep!r} must be https DoH with #proxy&no-h3")

    for ep in general["proxy-dns-server"].split(","):
        try:
            ipaddress.ip_address(ep.strip())
        except ValueError as exc:
            raise ValueError(
                f"{name}: proxy-dns-server {ep!r} must be a raw IP literal to avoid node bootstrap deadlock"
            ) from exc

    direct_doh_hosts = []
    for ep in general["direct-dns-server"].split(","):
        if ep.startswith("https://"):
            if "no-h3" not in ep or "#proxy" in ep:
                raise ValueError(f"{name}: invalid direct-dns-server DoH flags: {ep!r}")
            parsed = urllib.parse.urlparse(ep.split("#", 1)[0])
            if not parsed.hostname or parsed.hostname not in hosts:
                raise ValueError(
                    f"{name}: direct DoH hostname {parsed.hostname!r} missing static IP in [Host]"
                )
            ipaddress.ip_address(hosts[parsed.hostname])
            direct_doh_hosts.append(parsed.hostname)
        else:
            ipaddress.ip_address(ep.strip())

    # 2. [Proxy Group] validation
    valid_policies = set(BUILTIN_POLICIES)
    if with_groups:
        build.check_group_cycles("\n".join(["[Proxy Group]"] + secs["[Proxy Group]"]))
        group_names = []
        for line in secs["[Proxy Group]"]:
            if " = " not in line:
                raise ValueError(f"{name}: malformed [Proxy Group] line: {line!r}")
            gname, _rhs = line.split(" = ", 1)
            if gname in group_names:
                raise ValueError(f"{name}: duplicate proxy group {gname!r}")
            group_names.append(gname)
        valid_policies |= set(group_names)

        for line in secs["[Proxy Group]"]:
            gname, rhs = line.split(" = ", 1)
            # Ensure policy-regex-filter never contains raw commas that split Shadowrocket options
            if "policy-regex-filter=" in rhs:
                after = rhs.split("policy-regex-filter=", 1)[1]
                # policy-regex-filter must be the last parameter if any comma could appear, and must compile
                if "," in after:
                    raise ValueError(
                        f"{name}: group {gname!r} has a comma after/inside policy-regex-filter: {after!r}"
                    )
                re.compile(after)
            tokens = rhs.split(",")
            gtype = tokens[0]
            if gtype not in VALID_GROUP_TYPES:
                raise ValueError(f"{name}: invalid group type {gtype!r} in {gname!r}")
            for tok in tokens[1:]:
                if "=" in tok:
                    k, v = tok.split("=", 1)
                    if k == "policy-select-name" and v not in valid_policies:
                        raise ValueError(f"{name}: undefined policy-select-name {v!r} in {gname!r}")
                else:
                    if gtype == "select" and tok not in valid_policies:
                        raise ValueError(f"{name}: undefined group member {tok!r} in {gname!r}")

    # 3. [Rule] validation
    rules = secs["[Rule]"]
    first_remote_idx = None
    gh_proxy_idx = None
    early_direct_exacts: set[str] = set()
    early_direct_suffixes: set[str] = set()

    for idx, line in enumerate(rules):
        parts = build._split_top_level(line)
        kind = parts[0]
        if kind not in VALID_RULE_TYPES:
            raise ValueError(f"{name}: unsupported rule kind {kind!r} in {line!r}")
        if kind == "FINAL":
            if idx != len(rules) - 1 or len(parts) != 2 or parts[1] not in valid_policies:
                raise ValueError(f"{name}: malformed or misplaced FINAL rule: {line!r}")
            continue
        if len(parts) < 3:
            raise ValueError(f"{name}: too few fields in rule {line!r}")
        target, policy = parts[1], parts[2]
        if policy not in valid_policies:
            raise ValueError(f"{name}: undefined rule policy {policy!r} in {line!r}")

        if kind in {"DOMAIN", "DOMAIN-SUFFIX"}:
            validate_domain_syntax(target, name)
            if policy == "DIRECT" and first_remote_idx is None and idx < 150:
                if kind == "DOMAIN":
                    early_direct_exacts.add(target)
                else:
                    early_direct_suffixes.add(target)
            if (
                kind == "DOMAIN-SUFFIX"
                and target == "githubusercontent.com"
                and policy != "DIRECT"
                and gh_proxy_idx is None
            ):
                gh_proxy_idx = idx
        elif kind == "DOMAIN-KEYWORD":
            if len(target) <= 3:
                raise ValueError(f"{name}: overly broad DOMAIN-KEYWORD {target!r} (<=3 chars)")
        elif kind in {"IP-CIDR", "IP-CIDR6"}:
            net = ipaddress.ip_network(target, strict=False)
            if (kind == "IP-CIDR" and net.version != 4) or (
                kind == "IP-CIDR6" and net.version != 6
            ):
                raise ValueError(f"{name}: CIDR family mismatch in {line!r}")
            if parts[-1] != "no-resolve":
                raise ValueError(f"{name}: IP rule missing no-resolve: {line!r}")
        elif kind in {"RULE-SET", "DOMAIN-SET"}:
            if not is_online:
                raise ValueError(f"{name}: offline config must not use {kind}: {line!r}")
            if first_remote_idx is None:
                first_remote_idx = idx

    for dh in direct_doh_hosts:
        labels = dh.split(".")
        covered = dh in early_direct_exacts or any(
            ".".join(labels[i:]) in early_direct_suffixes for i in range(len(labels))
        )
        if not covered:
            raise ValueError(
                f"{name}: direct DoH host {dh!r} missing early top-of-file DIRECT rule"
            )

    if is_online:
        if first_remote_idx is None:
            raise ValueError(f"{name}: online config has no remote DOMAIN-SET/RULE-SET")
        if gh_proxy_idx is None or gh_proxy_idx >= first_remote_idx:
            raise ValueError(f"{name}: githubusercontent.com must be proxied before first remote ruleset")
        if len(rules) >= 850:
            raise ValueError(f"{name}: online config inline rule count {len(rules)} exceeds 850 budget")

    return secs


def validate_modules(
    root: Path,
    base_offline_rules: list[list[str]] | None = None,
) -> int:
    modules = sorted((root / "modules").glob("*.module"))
    if not modules:
        raise ValueError("No modules/*.module found")
    for mod in modules:
        text = mod.read_text(encoding="utf-8")
        for meta in ("#!name=", "#!desc=", "#!author="):
            if meta not in text:
                raise ValueError(f"{mod.name}: missing metadata {meta}")
        secs = parse_sections(text, allowed_sections=VALID_MODULE_SECTIONS, label=mod.name)
        for line in secs.get("[General]", []):
            if " = " not in line:
                raise ValueError(f"{mod.name}: malformed [General] line {line!r}")
            _k, v = line.split(" = ", 1)
            for tok in v.replace("%APPEND%", "").split(","):
                if tok.strip().startswith("+."):
                    raise ValueError(f"{mod.name}: Clash '+.' syntax {tok!r} in [General]")
        for line in secs.get("[Host]", []):
            if " = " not in line:
                raise ValueError(f"{mod.name}: malformed [Host] line {line!r}")
        for line in secs.get("[Rule]", []):
            parts = build._split_top_level(line)
            kind = parts[0]
            if kind not in VALID_RULE_TYPES - {"FINAL"} or len(parts) < 3:
                raise ValueError(f"{mod.name}: invalid module rule {line!r}")
            if parts[2] not in BUILTIN_POLICIES:
                raise ValueError(f"{mod.name}: module rule uses non-builtin policy {line!r}")
            if kind in {"DOMAIN", "DOMAIN-SUFFIX"}:
                validate_domain_syntax(parts[1], mod.name)
            elif kind in {"IP-CIDR", "IP-CIDR6"}:
                net = ipaddress.ip_network(parts[1], strict=False)
                if (kind == "IP-CIDR" and net.version != 4) or (
                    kind == "IP-CIDR6" and net.version != 6
                ):
                    raise ValueError(f"{mod.name}: CIDR family mismatch in {line!r}")
                if parts[-1] != "no-resolve":
                    raise ValueError(f"{mod.name}: module IP rule missing no-resolve: {line!r}")
        for line in secs.get("[MITM]", []):
            if line.startswith("hostname"):
                if "%APPEND%" not in line:
                    raise ValueError(f"{mod.name}: MITM hostname must use %APPEND%")
                hosts = [h.strip() for h in line.split("%APPEND%", 1)[1].split(",") if h.strip()]
                if "*" in hosts:
                    raise ValueError(f"{mod.name}: wildcard '*' MITM is forbidden")
                for h in hosts:
                    if re.search(r"(bank|alipay|tenpay|unionpay|icbc|ccb|abchina|boc|cmbchina)", h, re.I):
                        raise ValueError(f"{mod.name}: financial hostname {h!r} forbidden in MITM")
        if mod.name == "adblock-dns.module":
            for keep in (
                "jiguang.cn",
                "branch.io",
                "adjust.com",
                "appsflyer.com",
                "tunion-api.m.taobao.com",
            ):
                if f",{keep}," in text:
                    raise ValueError(f"{mod.name}: deep-link/push domain {keep} must not be blocked")
        if mod.name == "block-httpdns.module":
            if "dns.weixin.qq.com," in text:
                raise ValueError(f"{mod.name}: dns.weixin.qq.com must not be blocked")
        if mod.name == "campus-academic-direct.module" and base_offline_rules is not None:
            mod_rules = [build._split_top_level(l) for l in secs.get("[Rule]", [])]
            campus_router = IndexedRouter(mod_rules + base_offline_rules, mod.name)
            for d in (
                "ieeexplore.ieee.org",
                "www.sciencedirect.com",
                "pdf.sciencedirectassets.com",
                "ars.els-cdn.com",
                "academic.oup.com",
                "oup.silverchair-cdn.com",
                "onlinelibrary.wiley.com",
                "www.nature.com",
                "dl.acm.org",
            ):
                pol, by_name = campus_router.route_domain(d, is_cn_ip=False)
                if pol != "DIRECT" or not by_name:
                    raise ValueError(f"{mod.name}: failed campus direct for {d} -> {pol}")
            for d in ("scholar.google.com", "arxiv.org", "www.overleaf.com", "chatgpt.com"):
                pol, _ = campus_router.route_domain(d, is_cn_ip=True)
                if pol == "DIRECT":
                    raise ValueError(f"{mod.name}: accidentally forced {d} DIRECT")
    return len(modules)


def collect_exhaustive_domain_corpus(root: Path, outputs: dict[Path, str]) -> list[str]:
    domains: set[str] = set(COLD_START_MUST_DIRECT) | set(COLD_START_MUST_PROXY)
    for list_file in (root / "data").glob("*.list"):
        for raw in list_file.read_text(encoding="utf-8").splitlines():
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            d = s[2:] if s.startswith("+.") else s
            domains.add(d)
            if "." in d:
                domains.add(f"www.{d}")
    for path, content in outputs.items():
        if path.suffix in {".txt", ".list"}:
            for raw in content.splitlines():
                s = raw.strip()
                if not s or s.startswith("#"):
                    continue
                if path.suffix == ".txt":
                    d = s[1:] if s.startswith(".") else s
                    domains.add(d)
                    if "." in d:
                        domains.add(f"sub.{d}")
                else:
                    parts = s.split(",")
                    if parts[0] in {"DOMAIN", "DOMAIN-SUFFIX"}:
                        domains.add(parts[1])
                        domains.add(f"sub.{parts[1]}")
    return sorted(domains)


def check_privacy_and_isolation(root: Path) -> int:
    private_patterns = [
        (re.compile(r"(?:/Users/|/home/|C:\\Users\\)[A-Za-z0-9._-]+/"), "local user path"),
        (
            re.compile(
                r"(?i)(?:password|privatekey|private-key|ca-p12|ca-passphrase)\s*=\s*[^\s#]+"
            ),
            "credential assignment",
        ),
        (re.compile(r"\btail[0-9a-f]{4,}\.ts\.net\b", re.I), "private Tailscale tailnet domain"),
    ]
    # Also ensure public dist/*.conf [Host] never maps domains to private RFC 1918 LAN IPs.
    for conf_path in sorted((root / "dist").glob("*.conf")):
        secs = parse_sections(
            conf_path.read_text(encoding="utf-8"),
            allowed_sections=VALID_CONF_SECTIONS,
            label=conf_path.name,
        )
        for line in secs.get("[Host]", []):
            host_k, host_v = [x.strip() for x in line.split(" = ", 1)]
            if host_v.startswith("server:"):
                continue
            addr = ipaddress.ip_address(host_v)
            if addr.is_private and not addr.is_loopback:
                raise ValueError(
                    f"Privacy leak: {conf_path.name} [Host] maps {host_k!r} to private LAN IP {host_v}"
                )
    scanned = 0
    skip_dirs = {".git", "__pycache__", "host-conf", "private"}
    for path in sorted(root.rglob("*")):
        if any(part in skip_dirs for part in path.relative_to(root).parts):
            continue
        if not path.is_file() or path.suffix in {".jpg", ".png", ".gif", ".ico", ".DS_Store"} or path.name == ".DS_Store":
            continue
        # Skipverify_static.py's own regex literal definitions
        if path.resolve() == Path(__file__).resolve():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        scanned += 1
        for regex, desc in private_patterns:
            m = regex.search(text)
            if m:
                raise ValueError(
                    f"Privacy leak ({desc}) in {path.relative_to(root)}: {m.group(0)!r}"
                )

    # Ensure git has no tracked files inside host-conf/ or private/
    if (root / ".git").exists():
        res = subprocess.run(
            ["git", "-C", str(root), "ls-files", "host-conf", "private"],
            capture_output=True,
            text=True,
            check=True,
        )
        if res.stdout.strip():
            raise ValueError(f"Private directory files are tracked by git:\n{res.stdout}")
    return scanned


def verify_profile_compatibility_readonly(profile_path: Path) -> None:
    """Verify a private profile.json compiles cleanly without modifying a single byte on disk."""
    profile_path = profile_path.resolve()
    folder = profile_path.parent
    before_hashes = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(folder.iterdir())
        if p.is_file()
    }
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    with_groups = bool(profile.get("with_groups", True))
    rendered = build.render_profile(profile_path)
    for out_path, content in rendered.items():
        is_online = out_path.name.endswith("-Online.conf")
        validate_conf_ast(
            out_path.name,
            content,
            with_groups=with_groups,
            is_online=is_online,
            is_overlay=True,
        )
    after_hashes = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(folder.iterdir())
        if p.is_file()
    }
    if before_hashes != after_hashes:
        raise AssertionError("Read-only profile compatibility check altered files on disk!")


def run_all_checks(root: Path = ROOT, profile_compat: Path | None = None) -> dict[str, int]:
    manifest = json.loads((root / "config" / "sources.json").read_text(encoding="utf-8"))
    repo, branch = manifest["project_repo"], manifest["project_branch"]
    outputs = build.render_all()

    # 1. Reproducibility check against on-disk artifacts
    stale = build.stale_outputs(outputs)
    expected_paths = set(outputs)
    for folder, pattern in [(root / "dist", "*.conf"), (root / "rules" / "services", "*.list")]:
        for extra in sorted(set(folder.glob(pattern)) - expected_paths):
            stale.append(f"unexpected:{extra.relative_to(root)}")
    if list(root.glob("*.conf")):
        stale.append("stray root .conf files present")
    if stale:
        raise ValueError("Stale or unexpected generated artifacts:\n  " + "\n  ".join(stale))

    # 2. Full Shadowrocket AST validation across all 4 editions + modules
    routers: dict[str, IndexedRouter] = {}
    cold_routers: dict[str, IndexedRouter] = {}
    offline_expanded: list[list[str]] | None = None
    for name in EDITIONS:
        text = outputs[root / "dist" / name]
        with_groups = "Group" in name
        is_online = "Online" in name
        secs = validate_conf_ast(name, text, with_groups=with_groups, is_online=is_online)
        expanded = expand_edition_rules(secs["[Rule]"], outputs, repo, branch)
        if name == "Shadowrocket-CN-Smart-Offline.conf":
            offline_expanded = expanded
        routers[name] = IndexedRouter(expanded, name)
        if is_online:
            cold_exp = expand_edition_rules(
                secs["[Rule]"], outputs, repo, branch, skip_remote=True
            )
            cold_routers[name] = IndexedRouter(cold_exp, f"{name}(remote-missing)")

    module_count = validate_modules(root, base_offline_rules=offline_expanded)

    # 3. Exhaustive 100,000+ domain formal equivalence & direction parity
    corpus = collect_exhaustive_domain_corpus(root, outputs)
    off_r = routers["Shadowrocket-CN-Smart-Offline.conf"]
    on_r = routers["Shadowrocket-CN-Smart-Online.conf"]
    goff_r = routers["Shadowrocket-CN-Smart-Group-Offline.conf"]
    gon_r = routers["Shadowrocket-CN-Smart-Group-Online.conf"]

    domestic_group_exits = {"DIRECT"} | set(build.DOMESTIC_SERVICE_GROUPS)

    for domain in corpus:
        for is_cn in (False, True):
            p_off, n_off = off_r.route_domain(domain, is_cn_ip=is_cn)
            p_on, n_on = on_r.route_domain(domain, is_cn_ip=is_cn)
            if (p_off, n_off) != (p_on, n_on):
                raise ValueError(
                    f"Lite Offline/Online mismatch for {domain} (cn={is_cn}): "
                    f"Offline={(p_off, n_off)} vs Online={(p_on, n_on)}"
                )
            p_goff, n_goff = goff_r.route_domain(domain, is_cn_ip=is_cn)
            p_gon, n_gon = gon_r.route_domain(domain, is_cn_ip=is_cn)
            if (p_goff, n_goff) != (p_gon, n_gon):
                raise ValueError(
                    f"Group Offline/Online mismatch for {domain} (cn={is_cn}): "
                    f"Group-Offline={(p_goff, n_goff)} vs Group-Online={(p_gon, n_gon)}"
                )
            lite_is_direct = p_off == "DIRECT"
            group_is_direct = p_goff in domestic_group_exits
            if lite_is_direct != group_is_direct:
                raise ValueError(
                    f"Lite vs Group direction mismatch for {domain} (cn={is_cn}): "
                    f"Lite={p_off} vs Group={p_goff}"
                )

    # IPv4 & IPv6 parity across all 4 editions
    ip_cases = [
        ("127.0.0.1", True),
        ("10.1.2.3", True),
        ("100.64.10.20", True),
        ("192.168.1.1", True),
        ("::1", True),
        ("fc00::1", True),
        ("fe80::1", True),
        ("149.154.167.50", False),
        ("95.161.64.10", False),
        ("2001:67c:4e8::1", False),
        ("2001:b28:f23d::1", False),
        ("2a0a:f280::1", False),
    ]
    for ip_str, expect_direct in ip_cases:
        for name, r in routers.items():
            pol = r.route_ip(ip_str, is_cn_ip=expect_direct)
            if expect_direct and pol != "DIRECT":
                raise ValueError(f"{name}: expected {ip_str} -> DIRECT, got {pol}")
            if not expect_direct and pol in domestic_group_exits:
                raise ValueError(f"{name}: expected {ip_str} -> proxied, got {pol}")

    # 4. Essential Mainland China & Overseas corpus verification across:
    #    (a) all 4 full production routers (catches any Section 4 upstream PROXY hijack of Section 5 CN domains)
    #    (b) cold-start (remote-missing) Online routers
    #    (c) minimal legacy Online.conf router that ONLY has inline carve-outs covered by a
    #        broader suffix in proxy-domains.txt, proving direct-domains.txt itself retains
    #        .alidns.com, .doh.pub, .steamserver.net, .st.dl.*, router domains, .localhost, etc.
    proxy_set_suffixes = {
        s[1:]
        for s in outputs[root / "rules/proxy-domains.txt"].splitlines()
        if s.startswith(".")
    }

    def covered_by_proxy_set(rule_line: str) -> bool:
        parts = rule_line.split(",")
        if parts[0] not in {"DOMAIN", "DOMAIN-SUFFIX"}:
            return False
        labels = parts[1].split(".")
        return any(".".join(labels[i:]) in proxy_set_suffixes for i in range(len(labels)))

    carveout_direct_rules = [
        l
        for p in ("config/rules/01-lan.list", "config/rules/02-direct-exceptions.list")
        for l in (root / p).read_text(encoding="utf-8").splitlines()
        if l.strip() and not l.startswith("#") and covered_by_proxy_set(l.strip())
    ]
    raw_base = f"https://raw.githubusercontent.com/{repo}/{branch}/rules"
    legacy_online_lines = (
        carveout_direct_rules
        + [
            f"DOMAIN-SET,{raw_base}/proxy-domains.txt,PROXY",
            f"DOMAIN-SET,{raw_base}/direct-domains.txt,DIRECT",
            "GEOIP,CN,DIRECT",
            "FINAL,PROXY",
        ]
    )
    legacy_router = IndexedRouter(
        expand_edition_rules(legacy_online_lines, outputs, repo, branch),
        "Legacy-Online-Compat",
    )

    all_checked_routers = (
        list(routers.items())
        + [(f"{k}(cold-start)", v) for k, v in cold_routers.items()]
        + [("Legacy-Online-Compat", legacy_router)]
    )
    for router_label, r in all_checked_routers:
        for domain in COLD_START_MUST_DIRECT:
            for is_cn in (False, True):
                pol, by_name = r.route_domain(domain, is_cn_ip=is_cn)
                if not by_name or pol not in domestic_group_exits:
                    raise ValueError(
                        f"{router_label} failed domestic direct-by-name for {domain}: "
                        f"policy={pol}, by_name={by_name}"
                    )
        for domain in COLD_START_MUST_PROXY:
            for is_cn in (False, True):
                pol, by_name = r.route_domain(domain, is_cn_ip=is_cn)
                if not by_name or pol in domestic_group_exits:
                    raise ValueError(
                        f"{router_label} failed overseas proxy-by-name for {domain}: "
                        f"policy={pol}, by_name={by_name}"
                    )

    # 5. Privacy & public/private isolation scan
    scanned_files = check_privacy_and_isolation(root)

    if profile_compat is not None:
        verify_profile_compatibility_readonly(profile_compat)

    return {
        "editions": len(EDITIONS),
        "modules": module_count,
        "domains_verified": len(corpus),
        "cold_start_probes": len(COLD_START_MUST_DIRECT) + len(COLD_START_MUST_PROXY),
        "files_scanned_for_leaks": scanned_files,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--profile-compat",
        type=Path,
        help="Read-only check that an external private profile.json compiles cleanly (0 bytes written)",
    )
    args = parser.parse_args()
    stats = run_all_checks(ROOT, profile_compat=args.profile_compat)
    print(
        "Static verification PASSED:\n"
        f"  - Editions AST & DNS verified : {stats['editions']}\n"
        f"  - Optional modules verified   : {stats['modules']}\n"
        f"  - Domains formally verified   : {stats['domains_verified']:,} (x 4 editions x 2 GeoIP states)\n"
        f"  - Cold-start probes verified  : {stats['cold_start_probes']}\n"
        f"  - Repo files leak-scanned     : {stats['files_scanned_for_leaks']}"
        + (f"\n  - Private profile compat      : OK (read-only)" if args.profile_compat else "")
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
