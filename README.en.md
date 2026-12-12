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

<br>

<div align="center">

| 33,000+ | 4 | 26 | 4 | Weekly |
| :---: | :---: | :---: | :---: | :---: |
| cleaned domain rules | editions | policy groups | optional modules | upstream sync |

</div>

## Features

- **Precise routing**: China-region iCloud, App Store downloads, Apple Pay, Maps, 21Vianet / Azure China, Windows Update and Steam downloads go direct; global Apple, Microsoft, Google and AI services go through the proxy.
- **DNS leak protection**: overseas domains resolve through DoH sent via the proxy, domestic domains use domestic DoH; port 53 is hijacked and QUIC is blocked for proxied traffic. Exceptions: node hostname bootstrap and the domestic DoH fallback use plain `223.5.5.5` / `119.29.29.29`, and local names such as `.local` go to the system resolver. IPv4 only by default (`ipv6 = false`).
- **Cleaned data**: IP-check sites, overseas app variants and private trackers wrongly listed as Chinese upstream are removed; rule conflicts fail the build.
- **Two forms**: offline editions embed every rule in one file; online editions inline only the key domains of common overseas and domestic services (a few hundred rules) and load large lists via `DOMAIN-SET` for a smaller memory footprint. If the remote lists fail to download, those services are still routed by name.
- **Verifiable**: all four editions are built from the same sources; regression tests confirm each offline edition routes the same as its online counterpart (lite vs lite, group vs group). Lite and group editions cover services differently, so a few service domains can match different rules between them.

## Editions

| Edition | Size | Notes |
| --- | --- | --- |
| [**Online**](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf) · recommended | 18 KB | Lowest memory, rules update with the repository |
| [Group-Online](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Online.conf) | 28 KB | Adds 26 policy groups for per-service node selection |
| [Offline](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Offline.conf) | 1.15 MB | All rules embedded, no remote dependencies |
| [Group-Offline](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Offline.conf) | 1.15 MB | Offline plus 26 policy groups |

## Quick start

1. Import a profile either way, then tap it and select **Use Config**:
   - **One-tap import**: on iPhone / iPad, copy the matching line below and open it from the Safari address bar; Shadowrocket downloads the profile.
   - **Manual import**: copy a link from the table above and paste it under **Config → `+`**.

   **Online** (recommended)

   ```text
   shadowrocket://config/add/https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf
   ```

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

   <sub>GitHub does not allow `shadowrocket://` links to be clicked in a README, so use the copy button on a block and open it from Safari.</sub>
2. Pick a node on the home screen and set **Global Routing** to **Config**.
3. Enable **Disable STUN** in settings, then connect.

> [!IMPORTANT]
> Global Routing must be set to **Config**. Choosing Proxy or Direct bypasses every rule.

> [!TIP]
> Open **Request Log**: `www.10086.cn` should show `DIRECT` and `www.google.com` should show `PROXY`.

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
| [`adblock-dns`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/adblock-dns.module) | — | Domain-level blocking of ad networks, mobile ad SDKs and trackers |
| [`adblock-mitm`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/adblock-mitm.module) | Self-signed, local | Rewrites splash-ad APIs of Bilibili, Zhihu and Weibo |
| [`block-httpdns`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/block-httpdns.module) | — | Blocks common HttpDNS so apps fall back to standard DNS |
| [`corporate-vpn-template`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/corporate-vpn-template.module) | — | Coexist with a corporate VPN on macOS |

## Changelog

### 2026-12-12

Online editions pick this up when you update the profile in the app; re-download offline editions from the links above.

- **Online editions no longer depend on remote lists**: key domains of common overseas services (AI, Google, YouTube, X, Telegram, GitHub…) and common Chinese sites are written into the profile. If the remote lists fail to download, those services are still routed by name, the same as the offline editions.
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
python3 -m unittest discover -s tests        # offline regression tests
python3 scripts/sync_upstream.py             # refresh upstream snapshots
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
