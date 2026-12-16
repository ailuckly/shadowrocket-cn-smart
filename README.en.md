<div align="center">

# Shadowrocket CN Smart

**A precise, leak-resistant Shadowrocket profile for mainland China**

Domestic direct · Overseas proxied · Overseas DNS encrypted

[![Release](https://img.shields.io/github/v/release/ailuckly/shadowrocket-cn-smart?style=flat-square&color=1f6feb)](https://github.com/ailuckly/shadowrocket-cn-smart/releases/latest)
[![Check](https://img.shields.io/github/actions/workflow/status/ailuckly/shadowrocket-cn-smart/check.yml?branch=main&style=flat-square&label=check)](https://github.com/ailuckly/shadowrocket-cn-smart/actions/workflows/check.yml)
[![Last commit](https://img.shields.io/github/last-commit/ailuckly/shadowrocket-cn-smart?style=flat-square&color=555)](https://github.com/ailuckly/shadowrocket-cn-smart/commits/main)
[![Stars](https://img.shields.io/github/stars/ailuckly/shadowrocket-cn-smart?style=flat-square&color=e3b341)](https://github.com/ailuckly/shadowrocket-cn-smart/stargazers)
[![License](https://img.shields.io/badge/license-GPL--3.0-555?style=flat-square)](LICENSE)

[简体中文](README.md) · **English**

</div>

## Quick start

**[Download the online profile](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf)** · [Choose separate nodes for AI and media](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Online.conf)

Bring your own working node or provider subscription. This repository supplies routing rules only.

1. Copy the full HTTPS address below. In Shadowrocket, open **Config → ＋**, paste it and download.
2. Tap the downloaded profile and select **Use Config**. Look for the checkmark.
3. Choose a node on the home screen, set **Global Routing → Config**, then connect.

```text
https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf
```

<details>
<summary><b>Scan a QR code or open Shadowrocket from Safari</b></summary>

Scan with the iPhone camera from another screen.

<img src="docs/images/import-online.png" alt="Import the online routing profile in Shadowrocket" width="190" height="190">

On the same phone, paste this line into the Safari address bar. If the app does not open, use the HTTPS address under Config.

```text
shadowrocket://config/add/https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf
```

</details>

> **Upgrading from an older profile?** Back up custom changes, then refresh or re-import the entire profile. A remote list refresh alone cannot update router DNS mappings, early download exceptions or policy groups.

In **Request Log**, check that `www.10086.cn` goes to `DIRECT` and `www.google.com` to `PROXY` or its service group.

<div align="center">

| 33,000+ | 4 | 27 | 7 | Weekly |
| :---: | :---: | :---: | :---: | :---: |
| cleaned domain rules | editions | policy groups | optional modules | upstream sync |

</div>

## Features

- **Precise routing**: China-region iCloud, App Store and macOS software updates, Apple Pay, Maps, 21Vianet / Azure China, Windows Update and Steam China download CDNs go direct; global Apple, Microsoft, Google, GitHub and AI services go through the proxy. Home router admin domains, captive portals, STUN/console NAT and mesh VPNs are protected with `always-real-ip`.
- **DNS routing**: overseas domains resolve through DoH sent via the proxy, domestic domains use domestic DoH; port 53 is hijacked and QUIC is blocked for proxied traffic. Exceptions: node hostname bootstrap and the domestic DoH fallback use plain `223.5.5.5` / `119.29.29.29`, and local/router names go to the system resolver. IPv4 only by default (`ipv6 = false`; enable dual-stack via `ipv6-enable.module`).
- **Cleaned data**: IP-check sites, overseas-only editions of Chinese apps (CapCut, iQIYI Global, Lark Global, global game servers), VPS providers and private trackers wrongly listed as Chinese upstream are removed; rule conflicts or sudden upstream truncations fail the build.
- **Online and offline** — Online profiles embed about 800 rules and retrieve the large tables separately. Offline profiles include the full lists.
- **Static checks** compare default routing across all four editions with matching lists and both GeoIP answers. Separate checks cover missing remote tables.

## Editions

| Edition | Size | Notes |
| --- | --- | --- |
| [**Online**](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf) · recommended | 36 KB | Lowest memory, rules update with the repository |
| [Group-Online](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Online.conf) | 48 KB | Adds 27 policy groups for per-service node selection |
| [Offline](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Offline.conf) | 1.15 MB | All rules embedded, no remote dependencies |
| [Group-Offline](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Offline.conf) | 1.16 MB | Offline plus 27 policy groups |

<details>
<summary>Safari links for other editions</summary>

Group-Online

```text
shadowrocket://config/add/https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Online.conf
```

Offline

```text
shadowrocket://config/add/https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Offline.conf
```

Group-Offline

```text
shadowrocket://config/add/https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Offline.conf
```

</details>

## Routing order

```mermaid
flowchart LR
    A([Request]) --> B{LAN / reserved}
    B -- yes --> D1[DIRECT]
    B -- no --> C{China-region exceptions<br>Apple · Microsoft · Steam downloads}
    C -- yes --> D1
    C -- no --> E{Core overseas services<br>AI · Google · GitHub}
    E -- yes --> P1[PROXY / policy group]
    E -- no --> F{Overseas domain list}
    F -- yes --> P1
    F -- no --> G{Chinese domain list / .cn}
    G -- yes --> D1
    G -- no --> H{Resolved via proxied DoH<br>GEOIP CN}
    H -- yes --> D1
    H -- no --> P2[FINAL PROXY]

    classDef direct fill:#e6f4ea,stroke:#1a7f37,color:#1a7f37
    classDef proxy fill:#e8f0fe,stroke:#1f6feb,color:#1f6feb
    class D1 direct
    class P1,P2 proxy
```

## Modules

Add them under **Config → Modules → `+`**. Enabled modules survive main profile updates.

| Module | Certificate | Purpose |
| --- | :---: | --- |
| [`adblock-dns`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/adblock-dns.module) | — | Domain-level blocking of ad networks, splash-ad SDKs and trackers (preserves deep-links) |
| [`adblock-mitm`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/adblock-mitm.module) | Self-signed, local | Rewrites splash-ad APIs of Bilibili, Zhihu and Weibo |
| [`block-httpdns`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/block-httpdns.module) | — | Blocks third-party HttpDNS (preserves WeChat MMTLS) so apps use standard DNS |
| [`campus-academic-direct`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/campus-academic-direct.module) | — | Direct campus/institutional IP access to IEEE, ScienceDirect, Springer, Nature, etc. |
| [`ipv6-enable`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/ipv6-enable.module) | — | Enables dual-stack IPv6 for CERNET2 / IPv6-capable proxy nodes |
| [`tailscale-template`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/tailscale-template.module) | — | Replace the MagicDNS suffix locally to route only your own tailnet directly. [Instructions](docs/modules.md#tailscale) |
| [`corporate-vpn-template`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/corporate-vpn-template.module) | — | Coexist with a corporate VPN on macOS |

## Changelog

### v2.1.0 · 2026-12-16

Online editions pick this up when you update the profile in the app; re-download offline editions from the links above.

- **Shared rules** across all editions, with regression checks for older profiles and partial downloads.
- **Cold starts** now include major banks, payments, remote desktop and AI domains, with proxy exceptions under domestic suffixes.
- **Policy groups & 2025–2026 AI/Dev coverage**: added a dedicated `GitHub` group (keeping Copilot routed via `AI`); added `香港节点` to `谷歌服务`; expanded `AI`, `Gemini`, `Telegram` (including official IPv6 CIDRs), `TikTok` (CapCut/Lemon8) and `游戏平台` (HoYoverse/Kuro Global/Level Infinite); added San Jose, Silicon Valley, Seoul, Osaka and Kaohsiung datacenter names to region regexes.
- **Fake-IP, LAN router & download CDN polish**: added baseline `always-real-ip` covering LAN, captive portals, NTP, STUN/console NAT, Tailscale `*.ts.net` and common home router admin domains (`router.asus.com`, `tplogin.cn`, `miwifi.com`, etc. via `server:system`); added macOS update and Steam China download CDNs to direct exceptions.
- **Deeper upstream cleaning & shrink circuit-breaker**: excluded overseas-only app variants (`iq.com`, `larksuite.com`, `proximabeta.com`, etc.) and misclassified entries from `cn-lite`; added `min_entries` and >20% shrink protection to `sync_upstream.py`.
- **Three optional modules** add academic campus access, IPv6 and a Tailscale template.

### 2026-12-12

Online editions pick this up when you update the profile in the app; re-download offline editions from the links above.

- **Reduced reliance on remote lists**: key domains of common overseas services (AI, Google, YouTube, X, Telegram, GitHub…) and common Chinese sites are written into the profile. If the remote lists fail to download, those services are still routed by name, the same as the offline editions.
- **Mesh VPNs**: `100.64.0.0/10` stays inside the tunnel, so Tailscale and similar traffic is no longer bypassed while Shadowrocket is on.
- **Local development**: `*.localhost` points to this device; `.internal` (e.g. `host.docker.internal`) goes direct via system DNS.
- **Region groups**: info entries such as remaining traffic or expiry dates are skipped; `Chongqing` and `Helsingborg` no longer match Hong Kong or Singapore; English names match in any case.
- **Service groups**: Threads, `youtube-nocookie.com`, `yt.be`, TikTok US and the Prime Video CDN now go to their groups.
- **Bilibili international**: `bilibili.tv` and `biliintl.com` are proxied by name, so a China IP answer can no longer send them direct.
- **Engineering**: 48 regression tests, including acceptance checks for common services and missing remote lists; upstream sync builds a candidate before replacing the snapshot; new `scripts/check_remote.py` compares published rule files; private overlays cannot write into published folders.
- New [acceptance record](docs/acceptance.md), keeping rule simulation apart from on-device checks.

### v2.0.0 · 2026-11-20

Modular build, four editions, online editions, 26 policy groups and optional modules. See the [release notes](https://github.com/ailuckly/shadowrocket-cn-smart/releases/tag/v2.0.0) and earlier [Releases](https://github.com/ailuckly/shadowrocket-cn-smart/releases).

## Known limitations

- The Gemini fallback group checks node names and Google 204 connectivity only. It cannot verify regional eligibility, account access or chat responses. Gemini follows the home-screen node by default. In either Group edition, you can select the US, Singapore, Japan, Taiwan or South Korea group manually.
- Without the remote lists, names outside the embedded rules fall back to GeoIP. Verify DNS and WebRTC behavior on your device.

- Unlisted domains fall back to `GEOIP,CN`. Because DoH answers reflect the node's location, Chinese sites that also have overseas CDNs may be proxied. Issues are welcome.
- Captive-portal Wi-Fi may not show its login page; pause Shadowrocket, sign in, then reconnect.
- iOS allows only one active VPN, so a corporate VPN will disconnect Shadowrocket.

<details>
<summary><b>Updates</b></summary>

<br>

- **Online**: profile and rules are read from the `main` branch. Upstream is synced every Monday into a reviewed PR; refresh in the app after it is merged.
- **Offline**: larger changes ship as a new [release](https://github.com/ailuckly/shadowrocket-cn-smart/releases); download and re-import.
- **Legacy link**: `Shadowrocket-CN-Smart.conf` in each release mirrors the Offline edition, so v1.x links keep updating.

</details>

<details>
<summary><b>Build locally</b></summary>

<br>

Python 3.9+, no third-party dependencies.

```sh
python3 scripts/build.py                     # generate rules/ and dist/ from config/ and data/
python3 scripts/build.py --check             # verify generated files are current
python3 scripts/verify_static.py             # exhaustive AST, DNS & 100k+ domain equivalence verifier
python3 -m unittest discover -s tests        # offline regression tests
python3 scripts/sync_upstream.py             # refresh upstream snapshots (with shrink guard)
python3 scripts/build.py --profile host-conf/profile.json   # build a private overlay
```

`host-conf/` is git-ignored and holds private data such as corporate VPN gateways and intranet hosts.

</details>

## Sources & License

| Source | Usage | License |
| --- | --- | --- |
| [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat) | Chinese, overseas, Apple and Microsoft domain snapshots | GPL-3.0 |
| [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script) | Referenced via MetaCubeX geo-lite | [GPL-2.0](data/LICENSES/blackmatrix7-GPL-2.0.txt) |
| [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community) | Upstream domain categories | [MIT](data/LICENSES/v2fly-MIT.txt) |

Original templates, modules, scripts and docs are released under [GPL-3.0](LICENSE); upstream data keeps its original attribution and license. This project ships routing rules and modules only, contains no nodes, subscriptions or certificates, and is not affiliated with Shadowrocket.

<div align="center">

<br>

[![Star History](https://api.star-history.com/svg?repos=ailuckly/shadowrocket-cn-smart&type=Date)](https://star-history.com/#ailuckly/shadowrocket-cn-smart&Date)

<sub>If it helps you, a ⭐ is appreciated.</sub>

</div>
