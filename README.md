<div align="center">

# Shadowrocket CN Smart

**为中国大陆设计的 Shadowrocket 分流配置**

国内直连 · 境外代理 · 境外 DNS 加密

[![Release](https://img.shields.io/github/v/release/ailuckly/shadowrocket-cn-smart?style=flat-square&color=1f6feb)](https://github.com/ailuckly/shadowrocket-cn-smart/releases/latest)
[![Check](https://img.shields.io/github/actions/workflow/status/ailuckly/shadowrocket-cn-smart/check.yml?branch=main&style=flat-square&label=check)](https://github.com/ailuckly/shadowrocket-cn-smart/actions/workflows/check.yml)
[![Last commit](https://img.shields.io/github/last-commit/ailuckly/shadowrocket-cn-smart?style=flat-square&color=555)](https://github.com/ailuckly/shadowrocket-cn-smart/commits/main)
[![Stars](https://img.shields.io/github/stars/ailuckly/shadowrocket-cn-smart?style=flat-square&color=e3b341)](https://github.com/ailuckly/shadowrocket-cn-smart/stargazers)
[![License](https://img.shields.io/badge/license-GPL--3.0-555?style=flat-square)](LICENSE)

**简体中文** · [English](README.en.md)

</div>

## 快速导入（推荐在线版）

**[下载在线配置](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf)** · [需要给 AI 单独选节点？下载策略组版](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Online.conf)

请自备可用节点或机场订阅。下面的链接用于下载分流配置，请在「配置」页添加，避免误填到首页的节点订阅。

1. 复制下面的整行地址，打开 Shadowrocket → **配置 → ＋**，粘贴并下载。
2. 点下载好的配置，选择 **使用配置**，确认右侧出现 ✓。
3. 回到首页选节点，把 **全局路由** 设为 **配置**，连接即可。

```text
https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf
```

<details>
<summary><b>用手机扫码，或在 Safari 中直接打开 Shadowrocket</b></summary>

在电脑上查看本页时，用 iPhone 相机扫描下方二维码，按提示打开 Shadowrocket。

<img src="docs/images/import-online.png" alt="扫码导入 Shadowrocket 在线分流配置" width="190" height="190">

在同一台手机上，复制下方整行到 Safari 地址栏打开。若未跳转，请用上面的 HTTPS 地址在「配置」页添加。

```text
shadowrocket://config/add/https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf
```

</details>

> **从旧版升级** 请在「配置」页更新整份配置或重新导入。仅刷新规则表无法更新路由器解析、系统下载例外或策略组。自定义过配置请先备份。

打开 **请求日志**，访问 `www.10086.cn` 应显示 `DIRECT`，访问 `www.google.com` 应显示 `PROXY` 或对应策略组。详见[图文指南](docs/README.md)。

<div align="center">

| 33,000+ | 4 | 27 | 7 | 每周 |
| :---: | :---: | :---: | :---: | :---: |
| 清洗后的域名规则 | 发行版本 | 策略组 | 可选模块 | 上游同步 |

</div>

## 特性

- **精细分流**：中国区 iCloud、App Store 与 macOS 系统更新下载、Apple Pay、地图、世纪互联与 Azure 中国、Windows 更新、Steam 国内下载 CDN 直连；全球 Apple、Microsoft、Google、GitHub 与主流 AI 服务走代理。为常见路由器、公共 Wi-Fi 认证页、STUN 和组网域名设置真实 IP 例外。
- **DNS 分流**：境外域名默认经代理 DoH 解析，国内域名使用国内 DoH；劫持 53 端口，代理流量禁用 QUIC。例外：节点域名引导解析与国内 DoH 的备用使用明文 `223.5.5.5` / `119.29.29.29`，`.local` 与常见家用路由器后台交给系统 DNS。默认仅 IPv4（需双栈可叠加 `ipv6-enable` 模块）。
- **数据清洗**：剔除上游混入国内列表的查 IP 站、海外独立版应用（如 CapCut、iQIYI 国际版、Lark 国际版、国际服游戏）、机场/VPS 站与海外 PT 站；规则冲突或上游异常截断在构建时直接报错拦截。
- **在线与离线**　在线版内置约 800 条规则，大表从仓库加载。网络不稳定时可选内置全部规则的离线版。
- **静态验证**　四个版本共享服务定义。构建时用 10 万多个域名探针比较同版本、默认策略、完整规则下的分流方向，另测远程表缺失的场景。

## 版本

| 版本 | 体积 | 说明 | 链接 |
| --- | --- | --- | --- |
| **在线版** · 推荐 | 36 KB | 内存占用最低，规则随仓库更新 | [Online](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf) |
| 在线策略组版 | 48 KB | 另含 27 个策略组，可为 AI、GitHub、流媒体等单独选节点 | [Group-Online](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Online.conf) |
| 离线版 | 1.15 MB | 规则全部内置，无远程依赖 | [Offline](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Offline.conf) |
| 离线策略组版 | 1.16 MB | 离线 + 27 个策略组 | [Group-Offline](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Offline.conf) |

<sub>文件名依次为 `Shadowrocket-CN-Smart-Online.conf`、`Shadowrocket-CN-Smart-Group-Online.conf`、`Shadowrocket-CN-Smart-Offline.conf`、`Shadowrocket-CN-Smart-Group-Offline.conf`。策略组版导入后，除哔哩哔哩默认直连外，其余分组都跟随首页节点。</sub>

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

## 分流顺序

全局路由选择 **配置模式** 后，按以下顺序匹配。

```mermaid
flowchart LR
    A([请求]) --> B{局域网 / 保留地址}
    B -- 是 --> D1[DIRECT]
    B -- 否 --> C{中国区例外<br>Apple · 微软 · Steam 下载}
    C -- 是 --> D1
    C -- 否 --> E{核心境外服务<br>AI · Google · GitHub}
    E -- 是 --> P1[PROXY / 策略组]
    E -- 否 --> F{境外域名表}
    F -- 是 --> P1
    F -- 否 --> G{国内域名表 / .cn}
    G -- 是 --> D1
    G -- 否 --> H{代理 DoH 解析后<br>GEOIP CN}
    H -- 是 --> D1
    H -- 否 --> P2[FINAL PROXY]

    classDef direct fill:#e6f4ea,stroke:#1a7f37,color:#1a7f37
    classDef proxy fill:#e8f0fe,stroke:#1f6feb,color:#1f6feb
    class D1 direct
    class P1,P2 proxy
```

## 模块

在 **配置 → 模块 → `+`** 中按需添加，主配置更新不会影响已启用的模块。

| 模块 | 证书 | 用途 |
| --- | :---: | --- |
| [`adblock-dns`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/adblock-dns.module) | — | 域名级拦截广告联盟、移动开屏 SDK 与追踪域名（避开深链与返利跳转） |
| [`adblock-mitm`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/adblock-mitm.module) | 本机自签 | 改写 B站、知乎、微博的开屏广告接口，见[说明](docs/modules.md) |
| [`block-httpdns`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/block-httpdns.module) | — | 拦截常见第三方 HttpDNS（保留微信 MMTLS），强制遵循标准 DNS 分流 |
| [`campus-academic-direct`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/campus-academic-direct.module) | — | 高校校园网 / 研究所机构 IP 直连 IEEE、ScienceDirect、Springer、Nature 等文献库 |
| [`ipv6-enable`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/ipv6-enable.module) | — | 为 CERNET2 教育网、双栈网络与原生 IPv6 节点开启 IPv6 双栈支持 |
| [`tailscale-template`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/tailscale-template.module) | — | 仅为自己的 MagicDNS 后缀设置直连和系统 DNS，需[本地替换](docs/modules.md#tailscale) |
| [`corporate-vpn-template`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/corporate-vpn-template.module) | — | macOS 上与企业 VPN 共存，见[指南](docs/corporate-vpn.md) |

## 更新日志

### v2.1.0 · 2026-12-16

在线版在 App 中更新配置即可获得；离线版请从上表链接重新下载。

- **四版本同源构建**　新增实际旧版规则回归测试，检测远程表全部或部分加载失败时的域名冲突。
- **在线版首次连接**　内置主要银行、支付、运营商、远程桌面与 AI 域名，自动保留国内主域下需要代理的例外。
- **细分服务与策略组升级**：新增 `GitHub` 独立策略组（Copilot 流量前置归入 `AI` 组）；`谷歌服务` 补充 `香港节点` 候选；`AI` / `Gemini` 补齐 2025–2026 主流模型与 AI IDE；`Telegram` 补齐官方 IPv6 网段与媒体 CDN；地区组补齐圣何塞、硅谷、首尔、大阪、高雄等常见机房命名。
- **局域网、Fake-IP 与下载分流细节**：内置 `always-real-ip` 保护本地发现、Captive Portal、NTP、STUN/主机联机、Tailscale `*.ts.net` 与常见家用路由器管理域名（`router.asus.com`、`tplogin.cn`、`miwifi.com` 等交给网关 DNS 直连）；补充 macOS 系统更新与 Steam 国内白山云/边缘云下载 CDN 直连。
- **上游脏数据深度清洗与防截断保护**：从国内表进一步剔除 `iq.com`、`larksuite.com`、`proximabeta.com` 等锁大陆 IP 的海外版应用及误混入的机场/海外高校/PT 域名；`sync_upstream.py` 增加 `min_entries` 与 20% 骤减熔断保护。
- **新增三个可选模块**　校园网文献直连、IPv6 双栈和 Tailscale 模板。

### 2026-12-12

在线版在 App 中更新配置即可获得；离线版请从上表链接重新下载。

- **在线版减少对远程规则表的依赖**：常用境外服务（AI、Google、YouTube、X、Telegram、GitHub 等）与国内常用网站的关键域名直接写入配置。规则表首次没下载到时，这些服务仍按名分流，结果与离线版一致。
- **组网工具**：`100.64.0.0/10` 不再排除出隧道，开启 Shadowrocket 时 Tailscale 等设备间流量不再被绕开。
- **本地开发**：`*.localhost` 指向本机；`.internal`（如 `host.docker.internal`）直连并交给系统 DNS。
- **地区节点组**：排除「剩余流量」「到期」等信息节点；`Chongqing`、`Helsingborg` 不再误判为香港、新加坡节点；英文名不区分大小写。
- **服务分组**：Threads、`youtube-nocookie.com`、`yt.be`、TikTok 美区、Prime Video CDN 等归入对应分组。
- **哔哩哔哩海外版**：`bilibili.tv`、`biliintl.com` 按名走代理，不再可能因解析到国内 IP 而直连。
- **工程**：回归测试增至 48 项，新增常用服务验收与远程规则缺失场景；上游同步先完整构建再替换快照；新增 `scripts/check_remote.py` 核对线上规则文件；本机私有配置不能写入公开目录。
- 新增 [验收记录](docs/acceptance.md)，规则模拟与真机验收分开记录。

### v2.0.0 · 2026-11-20

模块化构建、四个版本、在线版、26 个策略组与可选模块，详见 [Release 说明](https://github.com/ailuckly/shadowrocket-cn-smart/releases/tag/v2.0.0)。更早版本见 [Releases](https://github.com/ailuckly/shadowrocket-cn-smart/releases)。

## 已知限制

- 「Gemini可用」按节点名称和 Google 204 连通性筛选候选，无法判断账号、地区权限或对话是否可用。Gemini 默认跟随首页节点。两种策略组版都能在「Gemini」中手动选择美国、新加坡、日本、台湾或韩国节点组。
- 远程表未加载时，未内置的域名仍依赖 GEOIP。系统 DNS、应用自己的解析方式及 WebRTC 行为需要在设备上核对。

- 未收录的域名由 `GEOIP,CN` 兜底。境外 DoH 按节点位置返回结果，同时有海外 CDN 的国内网站可能走代理，欢迎提 Issue 补充。
- 需要网页认证的公共 Wi-Fi 可能无法弹出认证页，先暂停 Shadowrocket 完成认证即可。
- iOS 同一时间只允许一个 VPN，开启企业 VPN 会断开 Shadowrocket。

<details>
<summary><b>更新方式</b></summary>

<br>

- **在线版**：配置与规则都从本仓库 `main` 分支读取。上游每周一自动同步并生成 PR，审核合并后在 App 内刷新即可。
- **离线版**：较大的改动会发布新版本，在 [Releases](https://github.com/ailuckly/shadowrocket-cn-smart/releases) 下载后重新导入。
- **旧链接**：Release 中的 `Shadowrocket-CN-Smart.conf` 与离线版内容一致，v1.x 的固定链接可以继续更新。

</details>

<details>
<summary><b>本地构建</b></summary>

<br>

需要 Python 3.9+，无第三方依赖。

```sh
python3 scripts/build.py                     # 由 config/ 与 data/ 生成 rules/ 与 dist/
python3 scripts/build.py --check             # 校验生成文件是否最新
python3 scripts/verify_static.py             # 静态检查 DNS 设置、域名分流与部分规则缺失场景
python3 -m unittest discover -s tests        # 离线回归测试
python3 scripts/sync_upstream.py             # 同步上游快照（含骤减熔断保护）
python3 scripts/build.py --profile host-conf/profile.json   # 生成本机私有配置
```

`host-conf/` 已被 Git 忽略，用于存放公司 VPN、内网域名等私有信息。

</details>

<details>
<summary><b>目录结构</b></summary>

<br>

```text
config/     源配置：General、策略组、分段规则、服务列表、清洗规则
data/       锁定 SHA-256 的上游域名快照
scripts/    构建与上游同步脚本
rules/      生成的 DOMAIN-SET 与服务 RULE-SET（在线版读取）
dist/       生成的四个配置文件
modules/    可选模块
tests/      离线回归测试（规则模拟；真机验收见 docs/acceptance.md）
docs/       导入指南、模块说明、企业 VPN 指南、验收记录
```

</details>

## 规则来源与许可

| 来源 | 用途 | 许可 |
| --- | --- | --- |
| [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat) | 国内、境外、Apple、Microsoft 域名快照 | GPL-3.0 |
| [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script) | 经 MetaCubeX geo-lite 引用 | [GPL-2.0](data/LICENSES/blackmatrix7-GPL-2.0.txt) |
| [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community) | 上游域名分类 | [MIT](data/LICENSES/v2fly-MIT.txt) |

项目自身的模板、模块、脚本与文档以 [GPL-3.0](LICENSE) 发布，上游数据保留原始署名与许可。本项目只提供分流规则与模块，不含任何节点、订阅或证书，与 Shadowrocket 官方无关。提交 Issue 或截图时请隐去节点、订阅与内网地址。

<div align="center">

<br>

[![Star History](https://api.star-history.com/svg?repos=ailuckly/shadowrocket-cn-smart&type=Date)](https://star-history.com/#ailuckly/shadowrocket-cn-smart&Date)

<sub>如果它对你有帮助，欢迎点一个 ⭐</sub>

</div>
