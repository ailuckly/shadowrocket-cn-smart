#!/usr/bin/env python3
"""Modular builder for Shadowrocket CN Smart (Offline & Git Auto-Update Editions + Personal Overlays)."""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
RULES_DIR = ROOT / "rules"
DIST_DIR = ROOT / "dist"

# Service groups in services.json whose default exit is domestic DIRECT rather than PROXY.
DOMESTIC_SERVICE_GROUPS = frozenset({"哔哩哔哩"})


def domain_rule(value: str, policy: str) -> str:
    """Convert exact domains and mihomo +. suffixes into Shadowrocket rules."""
    if policy not in {"DIRECT", "PROXY"}:
        raise ValueError(f"Unsupported policy: {policy}")
    suffix = value.startswith("+.")
    domain = value[2:] if suffix else value
    labels = domain.split(".")
    if (
        not domain
        or len(domain) > 253
        or domain != domain.lower()
        or any(
            not re.fullmatch(r"[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?", x)
            for x in labels
        )
    ):
        raise ValueError(f"Unsupported upstream domain: {value!r}")
    return f"{'DOMAIN-SUFFIX' if suffix else 'DOMAIN'},{domain},{policy}"


def rule_to_domain_set_entry(rule: str) -> str:
    """Convert DOMAIN / DOMAIN-SUFFIX rule to Shadowrocket DOMAIN-SET line."""
    kind, name, _policy = rule.split(",")
    if kind == "DOMAIN-SUFFIX":
        return f".{name}"
    if kind == "DOMAIN":
        return name
    raise ValueError(f"Not a domain rule: {rule}")


def load_list_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


def _earliest_cover(name: str, suffixes: dict):
    labels = name.split(".")
    found = None
    for start in range(len(labels)):
        candidate = ".".join(labels[start:])
        current = suffixes.get(candidate)
        if current is not None and (found is None or current[0] < found[0]):
            found = current
    return found


def authoritative_direct_suffixes(lines: list[str]) -> set[str]:
    suffixes = set()
    for line in lines:
        if line.startswith("DOMAIN-SUFFIX,"):
            parts = line.split(",")
            if len(parts) >= 3 and parts[2] == "DIRECT":
                suffixes.add(parts[1])
    return suffixes


def authoritative_overlay_targets(lines: list[str]) -> tuple[set[str], set[str]]:
    """Exact and suffix targets declared in a private profile's top_rules layer (#0)."""
    exacts: set[str] = set()
    suffixes: set[str] = set()
    for line in lines:
        parts = line.strip().split(",")
        if len(parts) >= 3:
            if parts[0] == "DOMAIN":
                exacts.add(parts[1])
            elif parts[0] == "DOMAIN-SUFFIX":
                suffixes.add(parts[1])
    return exacts, suffixes


def _may_match_domain_request(line: str) -> bool:
    """Whether a non DOMAIN/DOMAIN-SUFFIX rule line could decide a domain request."""
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return False
    parts = stripped.split(",")
    if parts[0] in {"IP-CIDR", "IP-CIDR6", "IP-ASN"} and parts[-1] == "no-resolve":
        return False
    return True


def collapse_duplicate_targets(
    lines: list[str],
    authoritative_suffixes=frozenset(),
    authoritative_exacts=frozenset(),
    authoritative_ip_rules=frozenset(),
    allow_cross_policy_drop: bool = False,
    curated=frozenset(),
) -> list[str]:
    """Drop rules already matched by an earlier exact, suffix or network rule.

    For standard two-policy builds (allow_cross_policy_drop=False), a narrower rule
    with a different policy under an earlier suffix raises ValueError unless that
    earlier suffix is an explicit direct exception or top-level profile override.
    A hand-written rule (in `curated`) that repeats an earlier name with another
    policy also raises: it would never take effect. Same-name overlaps between the
    bulk upstream tables are expected and the earlier table wins silently.
    For multi-group builds (allow_cross_policy_drop=True), earlier service-group
    suffixes intentionally claim subdomains before the bulk PROXY/DIRECT tables.
    """
    kept = []
    exacts = {}
    exact_pos = {}
    suffixes = {}
    ip_seen = {}
    conflicts = []
    seen = 0
    # Index in `kept` of the last rule this pass cannot see into that may still
    # match a domain request (keyword, DOMAIN-SET/RULE-SET, GEOIP, logic rules...).
    last_opaque = -1

    def tolerated(
        earlier_policy: str,
        policy: str,
        suffix: str | None,
        exact_name: str | None = None,
    ) -> bool:
        return (
            earlier_policy == policy
            or allow_cross_policy_drop
            or (suffix is not None and suffix in authoritative_suffixes)
            or (exact_name is not None and exact_name in authoritative_exacts)
        )

    def unreachable(name: str, policy: str, rule: str, kind: str) -> bool:
        cover = _earliest_cover(name, suffixes)
        if kind == "DOMAIN" and name in exacts:
            earlier = exacts[name]
            if rule in curated and not tolerated(
                earlier, policy, cover[1] if cover else None, exact_name=name
            ):
                conflicts.append(f"{rule} duplicates DOMAIN,{name},{earlier}")
            return True
        if cover is None:
            return False
        _order, suffix, cover_policy = cover
        if suffix == name:
            if rule in curated and not tolerated(cover_policy, policy, suffix):
                conflicts.append(f"{rule} duplicates DOMAIN-SUFFIX,{suffix},{cover_policy}")
            return True
        if not tolerated(cover_policy, policy, suffix):
            conflicts.append(f"{rule} covered by DOMAIN-SUFFIX,{suffix},{cover_policy}")
        return True

    for line in lines:
        if line.startswith(("IP-CIDR,", "IP-CIDR6,")):
            parts = line.split(",")
            net = ipaddress.ip_network(parts[1], strict=False)
            if (parts[0] == "IP-CIDR") != (net.version == 4):
                raise ValueError(f"CIDR family mismatch: {line}")
            # First match wins. A narrower exception BEFORE a wider network is valid.
            previous = next(
                (rule for earlier, rule in ip_seen.items()
                 if earlier.version == net.version and net.subnet_of(earlier)),
                None,
            )
            if previous is not None:
                # Allow an explicit private override only after top_rules itself passed validation.
                if previous not in authoritative_ip_rules and previous.split(",")[2:] != parts[2:]:
                    raise ValueError(f"Conflicting IP rules: {previous} vs {line}")
                continue
            ip_seen[net] = line
            if _may_match_domain_request(line):
                last_opaque = len(kept)
            kept.append(line)
            continue
        if not line.startswith(("DOMAIN,", "DOMAIN-SUFFIX,")):
            if _may_match_domain_request(line):
                last_opaque = len(kept)
            kept.append(line)
            continue
        kind, name, policy = line.split(",")
        if kind == "DOMAIN-SUFFIX":
            if unreachable(name, policy, line, kind):
                continue
            if exacts.get(name) == policy and exact_pos[name] > last_opaque:
                kept[exact_pos[name]] = None
                del exacts[name]
                del exact_pos[name]
            seen += 1
            suffixes[name] = (seen, name, policy)
            kept.append(line)
            continue
        if unreachable(name, policy, line, kind):
            continue
        exacts[name] = policy
        exact_pos[name] = len(kept)
        kept.append(line)

    if conflicts:
        raise ValueError("Unreachable domain rules:\n" + "\n".join(conflicts))
    return [line for line in kept if line is not None]


def load_upstream_groups(manifest: dict, filters: dict) -> dict[str, list[str]]:
    direct_single = set(filters["direct_single_labels"])
    proxy_cn_keep = set(filters["proxy_cn_keep"])
    direct_excluded = set(filters["direct_excluded_domains"])

    def is_direct_excluded(domain: str) -> bool:
        parts = domain.split(".")
        return any(".".join(parts[i:]) in direct_excluded for i in range(len(parts)))

    groups = {"PROXY": set(), "DIRECT": set()}
    for source in manifest["files"]:
        name = source["name"]
        if not re.fullmatch(r"[a-z!0-9-]+", name):
            raise ValueError(f"Invalid source name: {name}")
        raw = (DATA_DIR / f"{name}.list").read_bytes()
        if hashlib.sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError(
                f"Checksum mismatch: {name}; review upstream before updating lock"
            )
        values = raw.decode("utf-8").splitlines()
        if not values:
            raise ValueError(f"Empty source: {name}")
        min_entries = source.get("min_entries", 1)
        if len(values) < min_entries:
            raise ValueError(
                f"Source {name} has only {len(values)} entries (< min_entries={min_entries})"
            )
        for value in values:
            rule = domain_rule(value, source["policy"])
            label = value[2:] if value.startswith("+.") else value
            if (
                source["policy"] == "DIRECT"
                and value.startswith("+.")
                and "." not in label
                and label not in direct_single
            ):
                continue
            if source["policy"] == "DIRECT" and is_direct_excluded(label):
                continue
            if (
                name in {"apple", "microsoft"}
                and (label == "cn" or label.endswith(".cn"))
                and label not in proxy_cn_keep
            ):
                continue
            groups[source["policy"]].add(rule)

    cleaned = {}
    for policy, rules in groups.items():
        suffixes = {
            r.split(",")[1] for r in rules if r.startswith("DOMAIN-SUFFIX,")
        }
        deduped = {
            r
            for r in rules
            if not r.startswith("DOMAIN,") or r.split(",")[1] not in suffixes
        }
        cleaned[policy] = sorted(deduped)
    return cleaned


def name_router(lines: list[str]):
    """First-match policy for a domain request, as far as name rules can decide it.

    Returns None when no DOMAIN / DOMAIN-SUFFIX / DOMAIN-KEYWORD rule matches before
    the first rule a name alone cannot settle (GEOIP, remote sets, logic rules...).
    """
    exact: dict[str, tuple[int, str]] = {}
    suffixes: dict[str, tuple[int, str]] = {}
    keywords: list[tuple[int, str, str]] = []
    for i, line in enumerate(lines):
        stripped = line.strip()
        parts = stripped.split(",")
        if parts[0] == "DOMAIN":
            exact.setdefault(parts[1], (i, parts[2]))
        elif parts[0] == "DOMAIN-SUFFIX":
            suffixes.setdefault(parts[1], (i, parts[2]))
        elif parts[0] == "DOMAIN-KEYWORD":
            keywords.append((i, parts[1], parts[2]))
        elif _may_match_domain_request(stripped):
            break

    def route(name: str) -> str | None:
        hits = [h for h in (exact.get(name), _earliest_cover(name, suffixes)) if h]
        for i, word, policy in keywords:
            if word in name:
                hits.append((i, policy))
                break
        return min(hits)[1] if hits else None

    return route


def pinned_name_rules(candidates: list[str], reference_lines: list[str]) -> list[str]:
    """Name rules for key services, each pinned to the policy the offline edition gives it.

    Online editions inline these so a remote list that fails to load never leaves a
    known overseas service to GEOIP. DIRECT results are left out: GEOIP covers them.
    """
    route = name_router(reference_lines)
    pinned = []
    for line in candidates:
        parts = line.strip().split(",")
        if parts[0] not in {"DOMAIN", "DOMAIN-SUFFIX"}:
            continue
        policy = route(parts[1])
        if policy and policy != "DIRECT":
            pinned.append(f"{parts[0]},{parts[1]},{policy}")
    return pinned


def service_policy_for_edition(group_policy: str, *, with_groups: bool) -> str:
    """Resolve a services.json policy to its Group or Lite target policy."""
    if with_groups:
        return group_policy
    if group_policy == "DIRECT" or group_policy in DOMESTIC_SERVICE_GROUPS:
        return "DIRECT"
    return "PROXY"


def expand_service_rules(services: list[dict], *, with_groups: bool = True) -> list[str]:
    heading = (
        "# 3a. 细分服务策略组（内置；位于第 2 段中国区直连例外之后）。"
        if with_groups
        else "# 3a. 核心细分服务规则（与策略组版同源生成，确保四版本分流边界 100% 一致）。"
    )
    lines = [heading]
    for svc in services:
        lines.append(f"# {svc['comment']}")
        policy = service_policy_for_edition(svc["policy"], with_groups=with_groups)
        for entry in svc["rules"]:
            parts = entry.split(",")
            if parts[0] in {"IP-CIDR", "IP-CIDR6"} and parts[-1] == "no-resolve":
                lines.append(f"{parts[0]},{parts[1]},{policy},no-resolve")
            else:
                lines.append(f"{entry},{policy}")
    return lines


def _domain_rules(lines: list[str]) -> list[tuple[str, str]]:
    out = []
    for line in lines:
        parts = line.split(",")
        if len(parts) >= 3 and parts[0] in {"DOMAIN", "DOMAIN-SUFFIX"}:
            out.append((parts[0], parts[1]))
    return out


def prune_domain_set(
    rules: list[str], earlier: list[tuple[str, str]]
) -> list[str]:
    """Drop DOMAIN-SET entries that can never match.

    An entry is unreachable when an earlier rule (any policy) already claims it,
    or when a suffix inside the same set covers it (a DOMAIN-SET is one rule, so
    order inside it does not matter).
    """
    earlier_exacts = {n for k, n in earlier if k == "DOMAIN"}
    earlier_suffixes = {n for k, n in earlier if k == "DOMAIN-SUFFIX"}
    own_suffixes = {r.split(",")[1] for r in rules if r.startswith("DOMAIN-SUFFIX,")}

    def ancestors(name: str):
        labels = name.split(".")
        return (".".join(labels[i:]) for i in range(1, len(labels)))

    kept = []
    for rule in rules:
        kind, name, _policy = rule.split(",")
        if kind == "DOMAIN" and name in earlier_exacts:
            continue
        if name in earlier_suffixes or any(a in earlier_suffixes for a in ancestors(name)):
            continue
        if kind == "DOMAIN" and name in own_suffixes:
            continue
        if any(a in own_suffixes for a in ancestors(name)):
            continue
        kept.append(rule)
    return kept


def _curated_domain_rules_as_policy(lines: list[str], target_policy: str) -> list[str]:
    """Extract DOMAIN / DOMAIN-SUFFIX rules normalized to `target_policy`."""
    out = []
    for raw in lines:
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split(",")
        if parts[0] in {"DOMAIN", "DOMAIN-SUFFIX"} and len(parts) >= 2:
            out.append(f"{parts[0]},{parts[1]},{target_policy}")
    return out


def build_domain_sets(
    upstream: dict[str, list[str]],
    services: list[dict],
    lan_lines: list[str],
    direct_exc_lines: list[str],
    proxy_core_lines: list[str],
    direct_extra_lines: list[str],
) -> dict[str, list[str]]:
    """Share the same pruned sets between the public build and private overlays."""
    curated_proxy = list(_curated_domain_rules_as_policy(proxy_core_lines, "PROXY"))
    curated_direct = list(
        _curated_domain_rules_as_policy(
            lan_lines + direct_exc_lines + direct_extra_lines, "DIRECT"
        )
    )
    for svc in services:
        is_domestic = svc["policy"] == "DIRECT" or svc["policy"] in DOMESTIC_SERVICE_GROUPS
        pol = "DIRECT" if is_domestic else "PROXY"
        target_bucket = curated_direct if is_domestic else curated_proxy
        target_bucket.extend(_curated_domain_rules_as_policy(svc["rules"], pol))

    before_proxy = _domain_rules(lan_lines + direct_exc_lines)
    proxy_candidates = sorted(set(upstream["PROXY"]) | set(curated_proxy))
    proxy_rules = prune_domain_set(proxy_candidates, before_proxy)

    # Prune direct-domains.txt only against proxy_rules (which sits above it in Online.conf),
    # keeping 01-lan, 02-direct-exceptions (.alidns.com, .doh.pub, .steamserver.net, .st.dl.*)
    # and 04-direct-extra inside direct-domains.txt for cross-version Online compatibility.
    before_direct = _domain_rules(proxy_rules)
    direct_candidates = sorted(set(upstream["DIRECT"]) | set(curated_direct))
    direct_rules = prune_domain_set(direct_candidates, before_direct)
    return {"PROXY": proxy_rules, "DIRECT": direct_rules}


def proxy_exceptions(sets: dict[str, list[str]], direct_extra: list[str]) -> list[str]:
    """Keep narrow PROXY exceptions even if only the DIRECT list is available.

    The inline domestic rules may include a target that was removed from the
    remote DIRECT table during pruning. Check both sources of direct matches.
    """
    direct = name_router(sets["DIRECT"] + direct_extra)
    return [rule for rule in sets["PROXY"] if direct(rule.split(",")[1]) == "DIRECT"]


def build_ruleset_files(
    manifest: dict, pruned: dict[str, list[str]], services: list[dict],
) -> dict[Path, str]:
    version = manifest["version"]
    date = manifest["date"]
    outputs: dict[Path, str] = {}
    for key, filename, desc in [
        ("PROXY", "proxy-domains.txt", "境外域名 DOMAIN-SET（含清洗后的 Apple/Microsoft 全球域名）"),
        ("DIRECT", "direct-domains.txt", "国内直连域名 DOMAIN-SET（已清洗境外脏数据与海外独立版应用）"),
    ]:
        entries = sorted({rule_to_domain_set_entry(r) for r in pruned[key]})
        header = [
            f"# Shadowrocket CN Smart v{version} | {date} | {desc}",
            f"# 自动生成，请勿手工修改。共 {len(entries)} 条。",
        ]
        outputs[RULES_DIR / filename] = "\n".join(header + entries) + "\n"

    for svc in services:
        slug = svc["slug"]
        header = [
            f"# Shadowrocket CN Smart v{version} | {date} | {svc['policy']}: {svc['comment']}",
            f"# 自动生成，请勿手工修改。共 {len(svc['rules'])} 条。",
        ]
        outputs[RULES_DIR / "services" / f"{slug}.list"] = (
            "\n".join(header + svc["rules"]) + "\n"
        )

    return outputs


def apply_general_overlay(general_text: str, profile: dict | None) -> str:
    if not profile:
        return general_text.rstrip()
    lines = general_text.rstrip().splitlines()
    out = []
    skip_append = profile.get("skip_proxy_append", [])
    tun_append = profile.get("tun_excluded_routes_append", [])
    real_ip_append = profile.get("always_real_ip", [])
    overrides = profile.get("general_overrides", {})
    ambiguous = [
        key
        for key, append_field in [
            ("skip-proxy", "skip_proxy_append"),
            ("tun-excluded-routes", "tun_excluded_routes_append"),
            ("always-real-ip", "always_real_ip"),
        ]
        if key in overrides and profile.get(append_field)
    ]
    if ambiguous:
        raise ValueError(
            "Profile both overrides and appends to: "
            + ", ".join(ambiguous)
            + " (use either general_overrides or the *_append field)"
        )
    seen_keys = set()

    for line in lines:
        if " = " in line and not line.strip().startswith("#"):
            key, val = line.split(" = ", 1)
            seen_keys.add(key)
            if key == "skip-proxy" and skip_append:
                existing = [x.strip() for x in val.split(",") if x.strip()]
                merged = existing + [x for x in skip_append if x not in existing]
                line = f"skip-proxy = {','.join(merged)}"
            elif key == "tun-excluded-routes" and tun_append:
                existing = [x.strip() for x in val.split(",") if x.strip()]
                merged = [x for x in tun_append if x not in existing] + existing
                line = f"tun-excluded-routes = {','.join(merged)}"
            elif key == "always-real-ip" and real_ip_append:
                existing = [x.strip() for x in val.split(",") if x.strip()]
                merged = existing + [x for x in real_ip_append if x not in existing]
                line = f"always-real-ip = {','.join(merged)}"
            elif key in overrides:
                line = f"{key} = {overrides[key]}"
        out.append(line)

    extra_lines = []
    if real_ip_append and "always-real-ip" not in seen_keys:
        extra_lines.append("# 企业 VPN / 内网域名强制返回真实 IP，避免 Fake-IP 导致企业隧道不可达。")
        extra_lines.append(f"always-real-ip = {','.join(real_ip_append)}")
    for k, v in overrides.items():
        if k not in seen_keys:
            extra_lines.append(f"{k} = {v}")
    if extra_lines:
        out.append("")
        out.extend(extra_lines)
    return "\n".join(out)


def apply_host_overlay(host_text: str, profile: dict | None) -> str:
    if not profile or not profile.get("hosts"):
        return host_text.rstrip()
    lines = host_text.rstrip().splitlines()
    lines.append("# 本机私有 Host 映射（如企业内网服务）")
    for k, v in profile["hosts"].items():
        lines.append(f"{k} = {v}")
    return "\n".join(lines)


def _split_top_level(text: str) -> list[str]:
    """Split on commas that are not inside parentheses (logical rules nest them)."""
    parts, depth, buf = [], 0, []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return parts


def rewrite_rule_policies(rule_lines: list[str], rewrite: dict[str, str]) -> list[str]:
    """Point each rule's policy field at another policy (e.g. PROXY -> a fallback group)."""
    if not rewrite:
        return rule_lines
    out = []
    for line in rule_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            out.append(line)
            continue
        parts = _split_top_level(stripped)
        idx = 1 if parts[0] == "FINAL" else 2
        if len(parts) > idx and parts[idx] in rewrite:
            parts[idx] = rewrite[parts[idx]]
            line = ",".join(parts)
        out.append(line)
    return out


def apply_proxy_group_overlay(proxy_groups_text: str, profile: dict | None) -> str:
    """Rewrite PROXY members of the shared groups and prepend private groups.

    Private groups are inserted untouched, so they may still list PROXY
    (the home-screen node) as a manual escape hatch.
    """
    if not profile:
        return proxy_groups_text.rstrip()
    rewrite = profile.get("policy_rewrite", {})
    prepend = profile.get("proxy_groups_prepend", [])
    lines = proxy_groups_text.rstrip().splitlines()
    out: list[str] = []
    for line in lines:
        if rewrite and " = " in line and not line.lstrip().startswith("#"):
            name, rhs = line.split(" = ", 1)
            tokens = rhs.split(",")
            for i, tok in enumerate(tokens):
                if tok in rewrite:
                    tokens[i] = rewrite[tok]
                elif tok.startswith("policy-select-name="):
                    val = tok.split("=", 1)[1]
                    if val in rewrite:
                        tokens[i] = f"policy-select-name={rewrite[val]}"
            line = f"{name} = {','.join(tokens)}"
        out.append(line)
        if line.strip() == "[Proxy Group]" and prepend:
            out.append("# 本机私有策略组（Overlay 追加，优先于共享策略组）。")
            out.extend(prepend)
    return "\n".join(out)


def check_group_cycles(proxy_group_block: str) -> None:
    """Reject proxy groups that select each other in a loop, printing the loop."""
    members: dict[str, list[str]] = {}
    for raw in proxy_group_block.splitlines():
        line = raw.strip()
        if " = " not in line or line.startswith("#"):
            continue
        name, rhs = line.split(" = ", 1)
        tokens = _split_top_level(rhs)[1:]
        refs = []
        for tok in tokens:
            if tok.startswith("policy-select-name="):
                refs.append(tok.split("=", 1)[1])
            elif "=" not in tok:
                refs.append(tok)
        members[name.strip()] = refs

    state: dict[str, int] = {}
    path: list[str] = []

    def visit(group: str) -> None:
        state[group] = 1
        path.append(group)
        for ref in members[group]:
            if ref not in members:
                continue
            if state.get(ref) == 1:
                loop = path[path.index(ref):] + [ref]
                raise ValueError("Proxy group loop: " + " -> ".join(loop))
            if ref not in state:
                visit(ref)
        path.pop()
        state[group] = 2

    for group in members:
        if group not in state:
            visit(group)


def render_config(
    *,
    manifest: dict,
    general_text: str,
    host_text: str,
    proxy_groups_text: str | None,
    lan_lines: list[str],
    direct_exc_lines: list[str],
    proxy_core_lines: list[str],
    direct_extra_lines: list[str],
    upstream: dict[str, list[str]],
    services: list[dict],
    online_exceptions: list[str],
    mode: str,
    with_groups: bool,
    profile: dict | None = None,
) -> str:
    """Render one Shadowrocket .conf variant (offline/online x lite/group x optional overlay)."""
    version = manifest["version"]
    date = manifest["date"]
    repo = manifest["project_repo"]
    branch = manifest["project_branch"]
    raw_base = f"https://raw.githubusercontent.com/{repo}/{branch}/rules"

    edition_label = (
        f"{'策略组' if with_groups else '极简'}"
        f"{'离线单文件版' if mode == 'offline' else ' Git 自动更新版 (DOMAIN-SET)'}"
    )
    if profile:
        edition_label += f" + {profile.get('label', '本机私有 Overlay')}"

    header = [
        f"# Shadowrocket CN Smart v{version} · {edition_label} | {date}",
        "# 导入后选择：全局路由 → 配置。"
        + (
            "各服务策略组默认跟随首页节点（哔哩哔哩默认直连），可随时单点切换。"
            if with_groups
            else "PROXY 使用首页当前节点。"
        ),
        "# 国内服务与局域网直连，境外服务优先代理，未匹配域名经代理 DoH 解析后 CN 直连、其余代理。",
        (
            "# 规则已全量离线内置；不含节点账号或私钥，默认无需安装证书。"
            if mode == "offline"
            else "# 核心国内外服务与直连例外已内联，远程规则表缺失时仍按名分流；大体积域名表由本仓库 Git 自动更新（DOMAIN-SET 低内存模式）。"
        ),
        f"# GPL-3.0-only | https://github.com/{repo}",
    ]

    general_block = apply_general_overlay(general_text, profile)
    host_block = apply_host_overlay(host_text, profile)
    top_rules = list((profile or {}).get("top_rules", []))
    if top_rules:
        # Validate top_rules itself has no internal contradictions.
        collapse_duplicate_targets(top_rules, curated=frozenset(top_rules))
    overlay_exacts, overlay_suffixes = authoritative_overlay_targets(top_rules)
    auth_suffixes = authoritative_direct_suffixes(direct_exc_lines) | overlay_suffixes

    service_lines = expand_service_rules(services, with_groups=with_groups)
    curated = frozenset(
        top_rules
        + list(lan_lines)
        + list(direct_exc_lines)
        + service_lines
        + list(proxy_core_lines)
        + list(direct_extra_lines)
    )

    rule_lines: list[str] = []
    if top_rules:
        rule_lines.append("# 0. 本机私有高优先级规则（如企业 VPN 网关、内网域名、远程桌面直连）。")
        rule_lines.extend(top_rules)
        rule_lines.append("")

    rule_lines.extend(lan_lines)
    rule_lines.append("")
    rule_lines.extend(direct_exc_lines)
    rule_lines.append("")
    rule_lines.extend(service_lines)
    rule_lines.append("")
    rule_lines.extend(proxy_core_lines)

    if mode == "offline":
        rule_lines.append("")
        rule_lines.append(
            "# 4. 境外域名与 Apple/Microsoft 全球服务，优先于国内域名（已过滤中国区直连例外）。"
        )
        rule_lines.extend(upstream["PROXY"])
        rule_lines.append("")
        rule_lines.append("# 5. 国内服务域名。未被更早规则命中的 .cn 在本段直连。")
        rule_lines.extend(direct_extra_lines)
        rule_lines.extend(upstream["DIRECT"])
    elif mode == "online":
        if with_groups:
            rule_lines.append("")
            rule_lines.append(
                "# 3c. 细分服务 RULE-SET（Git 托管自动更新）：补充两次下载之间新增的服务域名。"
            )
            for svc in services:
                rule_lines.append(
                    f"RULE-SET,{raw_base}/services/{svc['slug']}.list,{svc['policy']}"
                )
        # Let updated service lists claim these hosts before the generic fallback.
        rule_lines.append("")
        rule_lines.append("# 国内直连后缀下的境外例外，远程代理表加载失败时仍按名代理。")
        rule_lines.extend(online_exceptions)
        rule_lines.append("")
        rule_lines.append(
            "# 4. 境外域名 DOMAIN-SET（本仓库 Git 自动更新，Shadowrocket 原生哈希/Trie 索引，显著降低 iOS 内存）。"
        )
        rule_lines.append(f"DOMAIN-SET,{raw_base}/proxy-domains.txt,PROXY")
        rule_lines.append("")
        rule_lines.append("# 5. 高频国内补充与国内域名 DOMAIN-SET（本仓库 Git 自动更新）。")
        rule_lines.extend(direct_extra_lines)
        rule_lines.append("")
        rule_lines.append(f"DOMAIN-SET,{raw_base}/direct-domains.txt,DIRECT")
    else:
        raise ValueError(f"Unknown mode: {mode}")

    rule_lines.append("")
    rule_lines.append(
        "# 6. 其余未命中域名经代理 DoH 解析后按 CN 地理库直连，防止长尾国内服务误走代理且不泄露 DNS。"
    )
    rule_lines.append("GEOIP,CN,DIRECT")
    rule_lines.append("FINAL,PROXY")

    rule_lines = collapse_duplicate_targets(
        rule_lines,
        authoritative_suffixes=auth_suffixes,
        authoritative_exacts=overlay_exacts,
        authoritative_ip_rules=frozenset(top_rules),
        allow_cross_policy_drop=with_groups,
        curated=curated,
    )

    policy_rewrite = (profile or {}).get("policy_rewrite", {})
    if policy_rewrite:
        defined = {
            l.split(" = ", 1)[0].strip()
            for l in (profile or {}).get("proxy_groups_prepend", [])
            if " = " in l
        }
        missing = set(policy_rewrite.values()) - defined
        if not with_groups or missing:
            raise ValueError(
                "policy_rewrite targets must be groups defined in proxy_groups_prepend "
                f"and need with_groups=true; undefined: {sorted(missing)}"
            )
        rule_lines = rewrite_rule_policies(rule_lines, policy_rewrite)
        header.insert(
            2,
            "# 本机 Overlay 策略重定向："
            + "，".join(f"{k} → {v}" for k, v in policy_rewrite.items())
            + "。",
        )

    parts = ["\n".join(header), general_block]
    if with_groups:
        assert proxy_groups_text is not None
        group_block = apply_proxy_group_overlay(proxy_groups_text, profile)
        check_group_cycles(group_block)
        parts.append(group_block)
    parts.append("[Rule]\n" + "\n".join(rule_lines).rstrip())
    parts.append(host_block)
    return "\n\n".join(parts) + "\n"


def render_all() -> dict[Path, str]:
    manifest = json.loads((CONFIG_DIR / "sources.json").read_text(encoding="utf-8"))
    version = manifest["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9.]+)?", version):
        raise ValueError(f"Invalid release version: {version}")

    filters = json.loads((CONFIG_DIR / "filters.json").read_text(encoding="utf-8"))
    services = json.loads(
        (CONFIG_DIR / "rules" / "services.json").read_text(encoding="utf-8")
    )
    general_text = (CONFIG_DIR / "general.ini").read_text(encoding="utf-8")
    host_text = (CONFIG_DIR / "host.ini").read_text(encoding="utf-8")
    proxy_groups_text = (CONFIG_DIR / "proxy-groups.ini").read_text(encoding="utf-8")

    lan_lines = load_list_lines(CONFIG_DIR / "rules" / "01-lan.list")
    direct_exc_lines = load_list_lines(
        CONFIG_DIR / "rules" / "02-direct-exceptions.list"
    )
    proxy_core_lines = load_list_lines(CONFIG_DIR / "rules" / "03-proxy-core.list")
    direct_extra_lines = load_list_lines(CONFIG_DIR / "rules" / "04-direct-extra.list")

    upstream = load_upstream_groups(manifest, filters)

    sets = build_domain_sets(
        upstream, services, lan_lines, direct_exc_lines, proxy_core_lines, direct_extra_lines
    )
    outputs = build_ruleset_files(manifest, sets, services)
    exceptions = proxy_exceptions(sets, direct_extra_lines)

    variants = [
        ("Shadowrocket-CN-Smart-Offline.conf", "offline", False),
        ("Shadowrocket-CN-Smart-Group-Offline.conf", "offline", True),
        ("Shadowrocket-CN-Smart-Online.conf", "online", False),
        ("Shadowrocket-CN-Smart-Group-Online.conf", "online", True),
    ]
    for filename, mode, with_groups in variants:
        outputs[DIST_DIR / filename] = render_config(
            manifest=manifest,
            general_text=general_text,
            host_text=host_text,
            proxy_groups_text=proxy_groups_text if with_groups else None,
            lan_lines=lan_lines,
            direct_exc_lines=direct_exc_lines,
            proxy_core_lines=proxy_core_lines,
            direct_extra_lines=direct_extra_lines,
            upstream=upstream,
            services=services,
            online_exceptions=exceptions,
            mode=mode,
            with_groups=with_groups,
        )
    return outputs


def render_profile(profile_path: Path) -> dict[Path, str]:
    manifest = json.loads((CONFIG_DIR / "sources.json").read_text(encoding="utf-8"))
    filters = json.loads((CONFIG_DIR / "filters.json").read_text(encoding="utf-8"))
    services = json.loads(
        (CONFIG_DIR / "rules" / "services.json").read_text(encoding="utf-8")
    )
    general_text = (CONFIG_DIR / "general.ini").read_text(encoding="utf-8")
    host_text = (CONFIG_DIR / "host.ini").read_text(encoding="utf-8")
    proxy_groups_text = (CONFIG_DIR / "proxy-groups.ini").read_text(encoding="utf-8")

    lan_lines = load_list_lines(CONFIG_DIR / "rules" / "01-lan.list")
    direct_exc_lines = load_list_lines(
        CONFIG_DIR / "rules" / "02-direct-exceptions.list"
    )
    proxy_core_lines = load_list_lines(CONFIG_DIR / "rules" / "03-proxy-core.list")
    direct_extra_lines = load_list_lines(CONFIG_DIR / "rules" / "04-direct-extra.list")
    upstream = load_upstream_groups(manifest, filters)

    sets = build_domain_sets(
        upstream, services, lan_lines, direct_exc_lines, proxy_core_lines, direct_extra_lines
    )
    exceptions = proxy_exceptions(sets, direct_extra_lines)

    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    out_dir = (profile_path.parent / profile.get("output_dir", ".")).resolve()
    prefix = profile.get("output_prefix", "Shadowrocket-CN-Smart-Host")
    with_groups = bool(profile.get("with_groups", True))

    outputs: dict[Path, str] = {}
    for mode, suffix in [("offline", "Offline"), ("online", "Online")]:
        outputs[out_dir / f"{prefix}-{suffix}.conf"] = render_config(
            manifest=manifest,
            general_text=general_text,
            host_text=host_text,
            proxy_groups_text=proxy_groups_text if with_groups else None,
            lan_lines=lan_lines,
            direct_exc_lines=direct_exc_lines,
            proxy_core_lines=proxy_core_lines,
            direct_extra_lines=direct_extra_lines,
            upstream=upstream,
            services=services,
            online_exceptions=exceptions,
            mode=mode,
            with_groups=with_groups,
            profile=profile,
        )
    check_private_targets(outputs)
    return outputs


PRIVATE_DIRS_IN_REPO = ("host-conf", "private")


def check_private_targets(outputs: dict[Path, str]) -> None:
    """Refuse overlay paths that could overwrite or join the published files."""
    root = ROOT.resolve()
    allowed = [root / name for name in PRIVATE_DIRS_IN_REPO]
    bad = []
    for path in outputs:
        target = path.resolve()
        if not target.is_relative_to(root):
            continue
        if not any(target.is_relative_to(folder) for folder in allowed):
            bad.append(str(target))
    if bad:
        raise ValueError(
            "Private overlay would be written inside the repository outside "
            + ", ".join(f"{n}/" for n in PRIVATE_DIRS_IN_REPO)
            + " (check output_dir / output_prefix):\n  "
            + "\n  ".join(bad)
        )


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def stale_outputs(outputs: dict[Path, str]) -> list[str]:
    return [
        display_path(path)
        for path, content in outputs.items()
        if not path.exists() or path.read_bytes() != content.encode("utf-8")
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify generated files without writing (rules/ and dist/, or the --profile overlays)",
    )
    parser.add_argument(
        "--profile",
        type=Path,
        help="Build personal private Overlay configs from a profile JSON (e.g. host-conf/profile.json)",
    )
    args = parser.parse_args()

    if args.profile:
        outputs = render_profile(args.profile)
        if args.check:
            stale = stale_outputs(outputs)
            if stale:
                raise SystemExit(
                    "Overlay configs are missing or stale (run python3 scripts/build.py "
                    f"--profile {args.profile}):\n  " + "\n  ".join(stale)
                )
            print(f"Checked {len(outputs)} overlay files: OK")
            return
        for path, content in outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode("utf-8"))
            print(f"Built overlay {display_path(path)}: {len(content.encode('utf-8')):,} bytes")
        return

    outputs = render_all()
    if args.check:
        stale = stale_outputs(outputs)
        expected_paths = set(outputs)
        for folder, pattern in [(DIST_DIR, "*.conf"), (RULES_DIR / "services", "*.list")]:
            for extra in sorted(set(folder.glob(pattern)) - expected_paths):
                stale.append(f"unexpected:{display_path(extra)}")
        if stale:
            raise SystemExit(
                "Generated artifacts are missing or stale (run python3 scripts/build.py):\n  "
                + "\n  ".join(stale)
            )
        print(f"Checked {len(outputs)} generated files in rules/ and dist/: OK")
    else:
        for path, content in outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode("utf-8"))
        expected_paths = set(outputs.keys())
        for folder, pattern in [(DIST_DIR, "*.conf"), (RULES_DIR / "services", "*.list")]:
            for existing in folder.glob(pattern):
                if existing not in expected_paths:
                    existing.unlink()
        for path in sorted(outputs):
            if path.parent == DIST_DIR:
                print(
                    f"Built {path.relative_to(ROOT)}: {len(outputs[path].encode('utf-8')):,} bytes"
                )
        print(f"Built {len(outputs)} total artifacts in rules/ and dist/.")


if __name__ == "__main__":
    main()
