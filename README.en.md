<div align="center">

# Shadowrocket CN Smart

Shadowrocket profiles for mainland China. Local and domestic traffic usually goes direct. Rules route overseas services through your proxy.

[![Release](https://img.shields.io/github/v/release/ailuckly/shadowrocket-cn-smart?style=flat-square&color=1f6feb)](https://github.com/ailuckly/shadowrocket-cn-smart/releases/latest)
[![Check](https://img.shields.io/github/actions/workflow/status/ailuckly/shadowrocket-cn-smart/check.yml?branch=main&style=flat-square&label=check)](https://github.com/ailuckly/shadowrocket-cn-smart/actions/workflows/check.yml)
[![License](https://img.shields.io/badge/license-GPL--3.0-555?style=flat-square)](LICENSE)

[简体中文](README.md) · **English** · [Setup guide (中文)](docs/README.md) · [Optional modules](#optional-modules) · [Project structure](#project-structure)

</div>

## Quick start

Install Shadowrocket and add a working node or provider subscription. Start with [**Online**](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf), or choose [Group-Online](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Online.conf) to pick separate nodes for Gemini, GitHub or YouTube.

1. Copy the Online URL below. Open **Config → ＋**, paste the URL and download the profile. The subscription field on the home screen is for nodes.
2. Tap the downloaded `.conf` and select **Use Config**. Look for the checkmark.
3. Pick a node on the home screen, set **Global Routing → Config**, then connect.

```text
https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf
```

<details>
<summary><b>Import Online with the iPhone camera or Safari</b></summary>

If you are reading this on another screen, scan the QR code with your iPhone. Continue from step 2 after downloading.

<img src="docs/images/import-online.png" width="190" height="190" alt="Scan to import the Online profile">

On the same phone, paste the entire line into the Safari address bar. If Shadowrocket does not open, use the HTTPS URL above.

```text
shadowrocket://config/add/https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf
```

</details>

**Check your routing** by visiting `www.10086.cn` and `www.google.com`. In **Request Log**, the first should show `DIRECT` and the second should show `PROXY` or the Google group (`谷歌服务`).

## Choose a profile

Enable one profile at a time. Long-press or right-click a link to copy its address, then follow the steps above.

| How to load rules | Use the home-screen node | Choose nodes by service |
| --- | --- | --- |
| Fetch remote lists for everyday use | [Online](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf) | [Group-Online](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Online.conf) |
| Keep all rules in one file if downloads are unreliable | [Offline](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Offline.conf) | [Group-Offline](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Offline.conf) |

In either Group edition, open `Gemini` and select `美国节点` (US) or `新加坡节点` (Singapore) to change the exit for Gemini alone. Select `PROXY` to follow the home-screen node again. The `Gemini可用` fallback checks node names and network connectivity. It cannot verify account access or regional eligibility.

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

## Optional modules

The profile works on its own. To add a feature, copy a `.module` link from the table, open **Config → Modules → ＋**, paste the URL, then download and enable the module. Add one at a time to make conflicts easier to spot.

For example, paste this URL into the module download dialog to block common ad domains without installing a certificate.

```text
https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/adblock-dns.module
```

| Module | What it does | Before you enable it |
| --- | --- | --- |
| [Ad blocking](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/adblock-dns.module) | Blocks domains used by ad networks, launch ads and trackers | No certificate needed |
| [Block HttpDNS](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/block-httpdns.module) | Blocks some apps’ built-in DNS requests | Disable it if an app stops loading |
| [Campus access](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/campus-academic-direct.module) | Uses your institution’s network for IEEE, ScienceDirect and other publishers | Requires institutional access |
| [IPv6](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/ipv6-enable.module) | Enables dual-stack networking | Both the network and node should support IPv6 |
| [Launch ad rewrites](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/adblock-mitm.module) | Rewrites launch ad requests for Bilibili, Zhihu and Weibo | Requires a local certificate and decrypts HTTPS traffic for selected hosts. Read the [certificate and privacy guide (中文)](docs/modules.md) |

**Edit these templates locally before importing.** Keep private addresses and network suffixes out of public repositories.

- [Corporate VPN template](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/corporate-vpn-template.module) · Set your gateway, intranet domains and DNS on macOS using the [VPN guide (中文)](docs/corporate-vpn.md).
- [Tailscale template](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/tailscale-template.module) · Replace `tailnet.example` with your own suffix using the [MagicDNS guide (中文)](docs/modules.md#tailscale).

## Updates and troubleshooting

- **Back up your customizations first.** Online profiles can refresh rule lists separately. To update policy groups, Host entries or embedded rules, refresh or re-import the entire profile under **Config**. Download a fresh copy for offline editions.
- **If a remote list fails to load**, the online profile still uses its embedded rules. Unmatched domains fall back to IP geolocation. Switch to the equivalent offline edition if this happens often.
- **To pin a version**, download an offline profile from [Releases](https://github.com/ailuckly/shadowrocket-cn-smart/releases). The links above track `main`, which also supplies the remote lists for online profiles.

## Project structure

Edit [config/](config/) to change routing. The build reads upstream snapshots from [data/](data/) and regenerates [dist/](dist/) and [rules/](rules/). Each build overwrites edits to generated files.

| Path | Contents |
| --- | --- |
| [config/](config/) | General settings, Host mappings, policy groups, filters and upstream revisions |
| [config/rules/](config/rules/) | LAN rules, direct exceptions, core proxy rules and service definitions |
| [data/](data/) | Upstream domain snapshots and licenses |
| [dist/](dist/) | Four ready-to-import `.conf` profiles |
| [rules/](rules/) | Domain lists and [service lists](rules/services/) for online profiles |
| [modules/](modules/) | Optional modules and templates |
| [scripts/](scripts/) | Build, upstream sync, static verification and remote download checks |
| [tests/](tests/) | Regression tests and historical rule samples |
| [docs/](docs/) | Setup guides, module instructions and [device checklist (中文)](docs/acceptance.md) |

<details>
<summary><b>Build and verify locally</b></summary>

Run these commands at the repository root with Python 3.9 or later. Only the standard library is required.

```sh
python3 scripts/build.py
python3 scripts/build.py --check
python3 scripts/verify_static.py
python3 -m unittest discover -s tests
```

Skip the first command to check existing files without rebuilding. After publishing, run `python3 scripts/check_remote.py` to compare public downloads with your local files.

</details>

## Sources & License

| Source | Usage | License |
| --- | --- | --- |
| [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat) | Chinese, overseas, Apple and Microsoft domain snapshots | GPL-3.0 |
| [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script) | Referenced via MetaCubeX geo-lite | [GPL-2.0](data/LICENSES/blackmatrix7-GPL-2.0.txt) |
| [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community) | Upstream domain categories | [MIT](data/LICENSES/v2fly-MIT.txt) |

The project’s code, profiles and documentation use [GPL-3.0](LICENSE). This independent project has no affiliation with Shadowrocket. Redact nodes, subscription URLs and intranet details when reporting issues.
