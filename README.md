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

<br>

<div align="center">

| 33,000+ | 4 | 27 | 6 | 每周 |
| :---: | :---: | :---: | :---: | :---: |
| 清洗后的域名规则 | 发行版本 | 策略组 | 可选模块 | 上游同步 |

</div>

## 特性

- **精细分流**：中国区 iCloud、App Store 与 macOS 系统更新下载、Apple Pay、地图、世纪互联与 Azure 中国、Windows 更新、Steam 国内下载 CDN 直连；全球 Apple、Microsoft、Google、GitHub 与主流 AI 服务走代理。家用路由器后台、公共 Wi-Fi 认证页、STUN/游戏联机与组网默认免受 Fake-IP 干扰。
- **DNS 防泄露**：境外域名默认经代理 DoH 解析，国内域名使用国内 DoH；劫持 53 端口，代理流量禁用 QUIC。例外：节点域名引导解析与国内 DoH 的备用使用明文 `223.5.5.5` / `119.29.29.29`，`.local` 与常见家用路由器后台交给系统 DNS。默认仅 IPv4（需双栈可叠加 `ipv6-enable` 模块）。
- **数据清洗**：剔除上游混入国内列表的查 IP 站、海外独立版应用（如 CapCut、iQIYI 国际版、Lark 国际版、国际服游戏）、机场/VPS 站与海外 PT 站；规则冲突或上游异常截断在构建时直接报错拦截。
- **两种形态**：离线版单文件内置全部规则；在线版内联银行支付、国内核心应用与主流境外服务（约 700 条），3.3 万条大表通过 `DOMAIN-SET` 低内存加载。即使首次启动或远程规则表完全加载失败，日常国内外主流服务仍 100% 按名分流。
- **形式化验证**：四个版本完全同源构建；静态验证器对全量 10 万+ 域名探针在双 GeoIP 状态下逐一证明「离线版 ≡ 在线版」且「极简版与策略组版的直连/代理边界 100% 一致」。

## 版本

| 版本 | 体积 | 说明 | 链接 |
| --- | --- | --- | --- |
| **在线版** · 推荐 | 35 KB | 内存占用最低，规则随仓库更新 | [Online](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf) |
| 在线策略组版 | 46 KB | 另含 27 个策略组，可为 AI、GitHub、流媒体等单独选节点 | [Group-Online](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Online.conf) |
| 离线版 | 1.15 MB | 规则全部内置，无远程依赖 | [Offline](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Offline.conf) |
| 离线策略组版 | 1.15 MB | 离线 + 27 个策略组 | [Group-Offline](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Group-Offline.conf) |

<sub>文件名依次为 `Shadowrocket-CN-Smart-Online.conf`、`Shadowrocket-CN-Smart-Group-Online.conf`、`Shadowrocket-CN-Smart-Offline.conf`、`Shadowrocket-CN-Smart-Group-Offline.conf`。策略组版导入后，除哔哩哔哩默认直连外，其余分组都跟随首页节点。</sub>

## 快速开始

1. 导入配置，任选一种方式，导入后点击该配置选择 **使用配置**：
   - **一键导入**：在 iPhone / iPad 上复制下面对应的一行，粘贴到 Safari 地址栏打开，Shadowrocket 会自动下载该配置。
   - **手动导入**：复制上表中的链接，在 Shadowrocket **配置 → `+`** 中粘贴下载。

   **在线版**（推荐）

   ```text
   shadowrocket://config/add/https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/dist/Shadowrocket-CN-Smart-Online.conf
   ```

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

   <sub>GitHub 不允许 README 中的 `shadowrocket://` 链接直接点击，所以需要点代码块右上角的复制按钮，再到 Safari 打开。</sub>
2. 回到首页选择节点，将 **全局路由** 设为 **配置**，然后连接即可。

> [!IMPORTANT]
> 全局路由必须是 **配置**（配置模式），选「代理」或「直连」会让全部规则失效。

> [!TIP]
> 打开 **请求日志**，访问 `www.10086.cn` 应显示 `DIRECT`，访问 `www.google.com` 应显示 `PROXY`，即说明分流生效。完整图文步骤见 [导入指南](docs/README.md)。日常微信语音视频、游戏联机、Tailscale / 远程桌面直连请保持默认的 STUN 开启；仅在跨境多账号防浏览器 WebRTC 探测真实 IP 时，才需在设置中手动打开「禁用 STUN」。

## 分流顺序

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
| [`corporate-vpn-template`](https://raw.githubusercontent.com/ailuckly/shadowrocket-cn-smart/main/modules/corporate-vpn-template.module) | — | macOS 上与企业 VPN 共存，见[指南](docs/corporate-vpn.md) |

## 更新日志

### v2.1.0 · 2026-12-15

在线版在 App 中更新配置即可获得；离线版请从上表链接重新下载。

- **四版本 100% 同源边界对齐**：极简版与策略组版现由同一套服务定义生成，消除两套列表手工维护的漂移；`scripts/verify_static.py` 对 10 万+ 域名探针完成形式化校验，确保四版本直连/代理边界完全一致。
- **在线版冷启动国内金融与日常全覆盖**：内联主要国有及股份制银行、银联/微信/支付宝支付、三大运营商、主流互联网主域与 CDN、国产手机/车机生态、远程桌面（ToDesk/向日葵）及国产大模型，远程规则未就绪时绝不误走代理触发风控。
- **细分服务与策略组升级**：新增 `GitHub` 独立策略组（Copilot 流量前置归入 `AI` 组）；`谷歌服务` 补充 `香港节点` 候选；`AI` / `Gemini` 补齐 2025–2026 主流模型与 AI IDE；`Telegram` 补齐官方 IPv6 网段与媒体 CDN；地区组补齐圣何塞、硅谷、首尔、大阪、高雄等常见机房命名。
- **局域网、Fake-IP 与下载分流细节**：内置 `always-real-ip` 保护本地发现、Captive Portal、NTP、STUN/主机联机、Tailscale `*.ts.net` 与常见家用路由器管理域名（`router.asus.com`、`tplogin.cn`、`miwifi.com` 等交给网关 DNS 直连）；补充 macOS 系统更新与 Steam 国内白山云/边缘云下载 CDN 直连。
- **上游脏数据深度清洗与防截断保护**：从国内表进一步剔除 `iq.com`、`larksuite.com`、`proximabeta.com` 等锁大陆 IP 的海外版应用及误混入的机场/海外高校/PT 域名；`sync_upstream.py` 增加 `min_entries` 与 20% 骤减熔断保护。
- **新增两款可选模块**：`campus-academic-direct.module`（校园网直连商业学术数据库下载论文，同时保持 Google Scholar 与 AI 走代理）与 `ipv6-enable.module`（一键开启 IPv6 双栈）；`adblock-dns` 移除深链与淘宝客跳转误杀风险。

### 2026-12-12

在线版在 App 中更新配置即可获得；离线版请从上表链接重新下载。

- **在线版不再依赖远程规则表**：常用境外服务（AI、Google、YouTube、X、Telegram、GitHub 等）与国内常用网站的关键域名直接写入配置。规则表首次没下载到时，这些服务仍按名分流，结果与离线版一致。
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
python3 scripts/verify_static.py             # 全量静态语法、DNS 防死锁与 10 万+ 域名一致性验证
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
