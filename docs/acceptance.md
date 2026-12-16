# 验收记录

验收分两部分，分开记录：

- **规则模拟**：仓库里的自动化测试按 Shadowrocket 的匹配顺序模拟分流结果。它只说明配置文件写得对，不代表客户端里的实际表现。
- **真机验收**：在 Shadowrocket 里实际操作。没有记录结果的项目，一律视为**未验证**。

## 一、规则模拟（`python3 -m unittest discover -s tests`）

| 覆盖内容 | 测试 |
| --- | --- |
| 常用境外服务（AI、Google、视频、社交通讯、开发、其他）在四个版本中都由按名规则代理，DNS 返回国内或境外 IP 都不直连 | `ServiceAcceptanceTests.test_overseas_services_are_proxied_by_name` |
| 国内常用服务按名直连 | `ServiceAcceptanceTests.test_domestic_services_are_direct_by_name` |
| 在线版远程规则表全部加载失败时，上述服务的结果与离线版相同 | `ServiceAcceptanceTests.test_online_without_remote_lists_matches_offline` |
| `localhost`、`*.localhost`、`.local`、`.lan`、`.home.arpa`、`.internal` 直连，并交给本机或系统 DNS | `LocalNetworkTests` |
| 境外查询只走经代理的加密 DNS，不回退到系统 DNS；直连域名只用国内 DNS | `ConfigV2Tests.test_security_and_structure_across_all_editions` |
| 地区组正则只选中对应地区，排除流量、到期等信息节点 | `test_config.py` 中的地区组用例（只在 Python 正则引擎下验证） |

### 升级与规则表异常

- `scripts/verify_static.py` 比较四个版本在同一快照下的默认路由。两份在线版分别模拟所有远程规则、仅代理表、仅直连表或全部服务表缺失。重点域名须按名命中，其他已命中的域名不得与完整配置的策略相反。
- `UpgradeTests` 使用 `v2.0.0` 和 `4934ea1` 的极简及策略组版原始规则顺序。样本位于 `tests/fixtures/`，仅去除注释和空行。新表不能覆盖旧文件中先匹配的规则，升级时请更新整个配置。
- 从实际配置的域名规则生成测试目标及子域名。静态检查不代表真实网络上的可用性。

模拟的局限：

- 不模拟 Shadowrocket 的 DNS 缓存、规则下载重试和超时。
- 地区组正则在 Python 中验证；Shadowrocket 使用的正则引擎是否完全一致，需要真机确认。
- 不涉及节点本身的可用性。

发布标签前，先确认 `main` 已更新，并运行 `python3 scripts/check_remote.py`。发布工作流先确认标签提交在 `origin/main` 历史中，未合入时直接失败。

- 标签指向当前提交时，逐字节比对 `main` 上引用的配置、模块与规则文件。
- 重跑历史标签时，使用 `--ref "$GITHUB_REF_NAME"` 比对标签快照，再使用 `--availability-only` 验证这些路径在 `main` 上仍能下载且内容非空。
- 下载检查失败后依次等待 30、90、240 秒重试。

## 二、真机验收

在"结果"一栏填写：日期、设备与系统版本、Shadowrocket 版本、使用的配置版本、通过或失败及现象。

| # | 场景 | 操作 | 预期 | 结果 |
| --- | --- | --- | --- | --- |
| 1 | 首次导入（无缓存） | 删除旧配置后导入在线版，立即打开请求日志，访问 `www.google.com`、`www.youtube.com`、`www.baidu.com`、`www.taobao.com` | 境外两项为 `PROXY`，国内两项为 `DIRECT`，命中的都是按名规则 | 未验证 |
| 2 | 远程规则表下载失败 | 复制一份在线版配置，把 `DOMAIN-SET` / `RULE-SET` 地址中的 `/main/` 改成一个不存在的分支后导入，重复第 1 项 | 结果与第 1 项相同 | 未验证 |
| 3 | 节点故障 | 选择一个不可用的节点，访问国内和境外网站 | 国内常用网站仍可打开；境外网站打不开；DNS 日志中没有发往运营商 DNS 的境外查询 | 未验证 |
| 4 | 网络切换 | 在 Wi-Fi 与蜂窝网络之间来回切换 | 不重开 Shadowrocket，国内外访问在短时间内恢复 | 未验证 |
| 5 | 局域网 | 访问路由器管理页（如 `192.168.1.1`）、局域网设备的 `.local` 名称 | 正常访问，请求日志为 `DIRECT` | 未验证 |
| 6 | 本机开发域名 | 在 Mac 上启动本地服务，访问 `http://localhost:端口` 和 `http://app.localhost:端口` | 两者都能打开，指向本机 | 未验证 |
| 7 | 公共 Wi-Fi 认证页 | 连接需要网页认证的 Wi-Fi | 认证页能正常弹出和登录 | 未验证 |
| 8 | 地区组（策略组版） | 打开"香港节点"等地区组，查看候选节点 | 只包含对应地区的节点，不含"剩余流量""到期"等信息节点；英文名大小写不同的节点也被选中 | 未验证 |
| 9 | 服务分组（策略组版） | 访问 YouTube、X、Telegram、ChatGPT，查看请求日志 | 分别命中 YouTube、Twitter、Telegram、AI 分组 | 未验证 |
| 10 | 二维码与链接 | 分别用相机扫码、Safari 唤起、在配置页粘贴 HTTPS 地址 | 均能下载同一在线版，选中后出现 ✓ | 未验证 |
| 11 | 休眠恢复 | 记录所选节点，锁屏或休眠后唤醒，先访问国内站点，再访问境外站点 | 无需切换节点即可恢复，记录失败时的 DNS 和请求日志 | 未验证 |
| 12 | 旧版升级 | 在旧版更新整个配置，检查系统更新域名与路由器后台 | `swcdn.apple.com` 和 `router.asus.com` 均直连 | 未验证 |
