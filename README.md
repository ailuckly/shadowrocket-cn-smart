<div align="center">

# Shadowrocket CN Smart

为中国大陆网络提供的 Shadowrocket 分流配置。局域网和国内服务优先直连，境外服务按规则走代理。

[![Release](https://img.shields.io/github/v/release/ailuckly/shadowrocket-cn-smart?style=flat-square&color=1f6feb)](https://github.com/ailuckly/shadowrocket-cn-smart/releases/latest)
[![Check](https://img.shields.io/github/actions/workflow/status/ailuckly/shadowrocket-cn-smart/check.yml?branch=main&style=flat-square&label=check)](https://github.com/ailuckly/shadowrocket-cn-smart/actions/workflows/check.yml)
[![License](https://img.shields.io/badge/license-GPL--3.0-555?style=flat-square)](LICENSE)

**简体中文** · [English](README.en.md) · [图文指南](docs/README.md) · [可选模块](#可选模块) · [项目结构](#项目结构)

</div>

## 快速导入

准备好 Shadowrocket 和可用节点或节点订阅。首次使用建议选 **[在线版](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf)**。如果想给 Gemini、GitHub 或 YouTube 单独选节点，直接选 [在线策略组版](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Online.conf)。

1. 复制下方在线版地址，到 **配置 → ＋** 粘贴并下载。首页的「订阅」用于添加节点。
2. 点下载好的 `.conf`，选择 **使用配置**，确认右侧出现 ✓。
3. 回到首页选节点，将 **全局路由** 设为 **配置**，然后连接。

```text
https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf
```

<details>
<summary><b>用 iPhone 扫码或在 Safari 中导入在线版</b></summary>

在电脑上打开本页时，用 iPhone 相机扫描下方二维码。下载完成后，从第 2 步继续。

<img src="docs/images/import-online.png" width="190" height="190" alt="扫码导入在线版配置">

在同一台手机上，复制整行到 Safari 地址栏打开。如果没有跳转，改用上面的 HTTPS 地址。

```text
shadowrocket://config/add/https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf
```

</details>

**验证分流**　切换到配置模式后，访问 `www.10086.cn` 和 `www.google.com`，在「请求日志」中查看结果。前者应命中 `DIRECT`，后者应命中 `PROXY` 或「谷歌服务」。

## 选择配置

只需启用一份主配置。长按或右键复制表中的下载链接，按上面的步骤导入。

| 使用场景 | 跟随首页节点 | 按服务单独选节点 |
| --- | --- | --- |
| 在线加载规则表，适合日常使用 | [在线版](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf) | [在线策略组版](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Online.conf) |
| 规则全部内置，适合规则表下载不稳定的网络 | [离线版](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Offline.conf) | [离线策略组版](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Offline.conf) |

策略组版中，打开「Gemini」并选择「美国节点」或「新加坡节点」，即可单独切换 Gemini 的出口。选回 `PROXY` 可跟随首页节点。「Gemini可用」只检测节点名称和网络连通性，无法验证账号权限或地区限制。

<details>
<summary>其他版本的 Safari 导入地址</summary>

在线策略组版

```text
shadowrocket://config/add/https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Online.conf
```

离线版

```text
shadowrocket://config/add/https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Offline.conf
```

离线策略组版

```text
shadowrocket://config/add/https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Offline.conf
```

</details>

## 可选模块

主配置可以独立使用。需要额外功能时，复制下表中的 `.module` 链接，在 **配置 → 模块 → ＋** 粘贴，点 **下载** 并启用。每次添加一个，方便排查冲突。

例如，想拦截常见广告域名，可以直接在模块下载框粘贴这一行，无需安装证书。

```text
https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/adblock-dns.module
```

| 模块下载 | 用途 | 使用条件 |
| --- | --- | --- |
| [轻量去广告](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/adblock-dns.module) | 拦截广告联盟、开屏 SDK 和追踪域名 | 无需证书 |
| [拦截 HttpDNS](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/block-httpdns.module) | 拦截部分 App 自带的 DNS 查询 | 若 App 加载异常，先关闭此模块 |
| [校园网文献直连](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/campus-academic-direct.module) | 让 IEEE、ScienceDirect 等使用学校或研究所出口 | 需有机构访问权限 |
| [IPv6 双栈](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/ipv6-enable.module) | 启用 IPv4 和 IPv6 | 网络和节点均需支持 IPv6 |
| [开屏广告改写](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/adblock-mitm.module) | 改写哔哩哔哩、知乎、微博的开屏接口 | 需本机证书，会解密指定主机的 HTTPS 流量。先读[证书与风险说明](docs/modules.md) |

**以下模板需先在本地编辑**，替换示例值后再导入。请勿公开真实内网地址或私有后缀。

- [企业 VPN 模板](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/corporate-vpn-template.module) · 在 macOS 上按[企业 VPN 指南](docs/corporate-vpn.md)填写网关、内网域名和 DNS。
- [Tailscale 模板](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/tailscale-template.module) · 按[MagicDNS 指南](docs/modules.md#tailscale)将 `tailnet.example` 替换为自己的后缀。

## 更新与排查

- **更新配置前先备份自定义内容。** 在线版可单独刷新远程规则表。要更新策略组、Host 或内置规则，请在「配置」页更新整份配置或重新导入。离线版重新下载对应文件即可。
- **规则表下载失败时**，在线版仍会使用内置规则，未命中的域名按 IP 所在地区分流。若经常下载失败，换用对应的离线版。
- **需要固定版本时**，从 [Releases](https://github.com/ailuckly/shadowrocket-cn-smart/releases) 下载离线版。上面的直链跟随 `main`，在线版也会从 `main` 读取规则表。

## 项目结构

修改分流规则时从 [config/](config/) 入手。构建脚本会读取 [data/](data/) 中的上游快照，重新生成 [dist/](dist/) 和 [rules/](rules/)。直接编辑生成文件的改动会在下次构建时被覆盖。

| 路径 | 内容 |
| --- | --- |
| [config/](config/) | 基础设置、Host、策略组、过滤条件和上游版本 |
| [config/rules/](config/rules/) | 局域网、直连例外、核心代理规则和服务分类 |
| [data/](data/) | 上游域名快照及许可文件 |
| [dist/](dist/) | 可直接导入的四份 `.conf` 主配置 |
| [rules/](rules/) | 在线版加载的域名表和[服务规则表](rules/services/) |
| [modules/](modules/) | 可选模块和本地模板 |
| [scripts/](scripts/) | 构建、上游同步、静态验证和远程下载检查 |
| [tests/](tests/) | 回归测试与历史规则样本 |
| [docs/](docs/) | 导入指南、模块说明与[真机验收清单](docs/acceptance.md) |

<details>
<summary><b>本地构建与验证</b></summary>

使用 Python 3.9 或更高版本，在仓库根目录运行，无需第三方依赖。

```sh
python3 scripts/build.py
python3 scripts/build.py --check
python3 scripts/verify_static.py
python3 -m unittest discover -s tests
```

如只需检查当前产物，跳过第一行。发布后可运行 `python3 scripts/check_remote.py` 核对线上文件。

</details>

## 规则来源与许可

| 来源 | 用途 | 许可 |
| --- | --- | --- |
| [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat) | 国内、境外、Apple、Microsoft 域名快照 | GPL-3.0 |
| [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script) | 经 MetaCubeX geo-lite 引用 | [GPL-2.0](data/LICENSES/blackmatrix7-GPL-2.0.txt) |
| [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community) | 上游域名分类 | [MIT](data/LICENSES/v2fly-MIT.txt) |

项目代码、配置和文档采用 [GPL-3.0](LICENSE)。本项目独立维护，与 Shadowrocket 官方无关。提交问题时请隐去节点、订阅地址和内网信息。
