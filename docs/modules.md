# 模块与证书

[项目首页](../README.md) · [导入指南](README.md) · [企业 VPN 共存](corporate-vpn.md)

主配置不包含广告改写与 HTTPS 解密。以下模块在 **配置 → 模块 → `+`** 中按需添加，主配置更新后仍然保留。

| 模块 | 原理 | 证书 | 说明 |
| --- | --- | --- | --- |
| [`adblock-dns`](../modules/adblock-dns.module) | 域名 `REJECT` | 不需要 | 拦截广告联盟、移动开屏 SDK 与追踪域名；已避开深链（Adjust/AppsFlyer/Branch）、极光推送与淘宝客返利域名 |
| [`adblock-mitm`](../modules/adblock-mitm.module) | `URL Rewrite` + MITM | 需要本机自签 | 改写 B站、知乎、微博开屏广告接口 |
| [`block-httpdns`](../modules/block-httpdns.module) | 拦截 HttpDNS | 不需要 | 拦截第三方 HttpDNS（保留微信 MMTLS），强制遵循标准 DNS 分流 |
| [`campus-academic-direct`](../modules/campus-academic-direct.module) | 学术库 `DIRECT` | 不需要 | 高校校园网 / 研究所机构 IP 直连 IEEE、ScienceDirect、Springer、Nature 等文献库，Google Scholar 与 AI 仍走代理；离校后关闭即可 |
| [`ipv6-enable`](../modules/ipv6-enable.module) | `ipv6 = true` | 不需要 | 为 CERNET2 教育网、双栈宽带/5G 或支持原生 IPv6 的代理节点开启双栈；若节点不支持 IPv6 请保持关闭 |
| [`corporate-vpn-template`](../modules/corporate-vpn-template.module) | 本地模板 | 不需要 | macOS 上与企业 VPN 共存，需先替换占位 IP/域名后本地导入，见[指南](corporate-vpn.md) |
| [`tailscale-template`](../modules/tailscale-template.module) | 私有域名直连 | 不需要 | 仅限本机替换后导入 |

## Tailscale

1. 在已连接 Tailscale 且启用 MagicDNS 的设备上，确认系统可以解析自己设备的完整域名。
2. 下载模板，把所有 `tailnet.example` 替换为自己的 MagicDNS 后缀，例如 `example-name.ts.net`。不要包含设备名或前置星号。
3. 将修改后的文件作为本地模块启用。用自己的设备名检查请求日志，预期为 `DIRECT`。其他用户的 `ts.net` 域名保持原有策略。

在 macOS 的 Split DNS 环境下，如果系统能解析设备名，但模块中的 `server:system` 无法解析，请确认 Tailscale 已连接且 MagicDNS 已启用。可仅将自己私有后缀对应的 `[Host]` 行改为 `*.example-name.ts.net = server:100.100.100.100`（替换示例后缀），再重试。请保留全局 DNS 设置。参见 [Tailscale 本地 DNS 解析器说明](https://tailscale.com/kb/1381/what-is-quad100)。

请勿将编辑后的模块或真实后缀上传到公开仓库。iOS 同时只能启用一个 VPN，此模板不能让两个 VPN 同时运行。

## 关于 `adblock-mitm`

- 只解密 4 个主机：`app.bilibili.com`、`api.zhihu.com`、`sdkapp.uve.weibo.com`、`wbapp.uve.weibo.com`，不含任何银行或支付域名；同时仅对这 4 个接口主机拦截 `UDP 443`（QUIC），使其自动回退到 TCP HTTPS 接受开屏改写，不影响视频流使用 QUIC。
- 其中 B站、知乎、微博是业务 API 主机，开启后这些主机的全部请求（包括登录凭证）都会在本机解密再转发，改写只作用于广告接口。如果介意，只使用 `adblock-dns` 即可。
- 个别 App 启用了证书固定，开启后可能整体无法联网，关闭模块即可恢复。
- 本项目不分发任何证书或私钥，请在自己的设备上生成。

## 生成并信任证书

**iOS / iPadOS**

1. Shadowrocket → 配置 → 当前配置右侧 `ⓘ` → **HTTPS 解密**，打开开关。
2. **证书 → 生成新的 CA 证书 → 安装证书**。
3. 系统设置 → 已下载描述文件 → 安装。
4. 通用 → 关于本机 → 证书信任设置 → 打开该证书的完全信任。

**macOS**

1. 在 Shadowrocket 中按同样路径开启 HTTPS 解密并生成证书。
2. 安装到登录钥匙串，在钥匙串访问中将该证书设为 **始终信任**。

完成后启用模块并重新连接。

## 排查

某个 App 异常时，先逐个关闭模块定位；在请求日志中找到被 `REJECT` 的域名后，欢迎提交 Issue。
