# PonWrt CI — Nokia XG-040G-TF UBI

自用构建配置。基于 [Kahen/PonWrt-CI-UBI](https://github.com/Kahen/PonWrt-CI-UBI) 的设备发现、feeds 锁定、PON 支持和镜像校验。仅构建 [pbs05/ponwrt](https://github.com/pbs05/ponwrt) 的 `airoha/an7581` / `nokia_xg-040g-tf-ubi`。**不适用于 XG-140G-TF、XG-040G-MD、XG-040G-MF 或原厂非 UBI 布局。** 本仓库不修改板级 DTS、光口校准或运营商认证逻辑。

## 构建

1. 启用 fork 的 Actions。进入 **Actions → Build Nokia XG-040G-TF UBI → Run workflow**。
2. 第一次选 `base`；如只想确认 feeds、软件包选择和依赖，先勾选 `preflight`。取消勾选才会完整编译。
3. 可单选 `openclash`、`nikki` 或 `combined`；`all` 独立构建四个变体，一个失败不取消另两个。任务手动触发，不自动发 Release。
4. 成功后从 Actions 对应运行的 Artifacts 下载 `XG-040G-TF-ubi-<变体>`。包含升级/恢复镜像、包清单、源码及 feeds 版本和 SHA256SUMS。失败看对应 diagnostics。
5. 默认 sysupgrade FIT 上限 **80 MiB**，是 CI 留空间的保守预算，不是 NAND 的通用保证。超限的变体不上传固件；设备实际剩余 UBI 空间须自行核对。

| 变体 | 内容 |
| --- | --- |
| base | PON + 中文 LuCI、MosDNS、`tc-full`、`nlbwmon` + LuCI、Lucky、SSH Tunnel + LuCI、socat、WeChatPush |
| openclash | 基础版 + OpenClash + 固定 Mihomo Meta 核心 |
| nikki | 基础版 + Nikki + 固定 Mihomo Meta 核心 |
| combined | 基础版 + OpenClash 和 Nikki，同一镜像共用一份 Mihomo Meta 核心 |
| fusion | 实验分支：双插件版 + IGMP Proxy（IPTV 组播），保留已内置的 FullCone 但默认关闭 |

融合版只借鉴功能，不导入论坛固件的二进制、内核模块、DTS、PON 配置或校准文件。PON、引导及设备身份仍用 PonWrt 的 XG-040G-TF UBI 路线。IGMP Proxy 随镜像安装，但没有默认上游或下游；部署时需要按运营商 IPTV 专用接口、VLAN 和接收端配置，不能把互联网 WAN 或任意 LAN 当作默认。只有需要 UDP 打洞时才试开 FullCone，并确认 nlbwmon、DNS 和代理仍正常。升级保留配置时旧设置不会被固件默认值替换，先检查。

双插件版的出厂配置两者均关闭；启用时只选一个接管透明代理，切换前先停用另一个。保留旧配置升级时，刷机前也应先关闭已有代理，勿同时启用。

原 ServerChan LuCI 上游改名为 WeChatPush（`luci-app-wechatpush`）。此处把“tc 流量监控”实现为 `tc -s` 查看队列计数、LuCI/带宽监控查看终端统计。硬件转发或桥接可能绕过 Linux 软件计数；不把两者当作全部流量计量。安装包不预置任何订阅、推送密钥、SSH 私钥或 WAN 放行规则。启用透明代理前先决定由哪个组件接管 DNS；不要让 MosDNS 与代理互相转发形成回路。OpenClash 核心随镜像集成，镜像内核心软链接不等于以后更新成功，升级核心后应检查路径、文件权限和运行状态。

## 刷机前

- 未经实机验证的构建，不用于家里主线路。保留本机原始 `bosa` 和 `ri`、当前网络设置和回退镜像；不要上传或共用本机光口数据。
- 先确认设备标签、`ubus call system board`、`cat /proc/mtd`、`ubinfo -a` 和引导链。只有当前布局已匹配，才使用对应的 `sysupgrade.itb`；运行 `sysupgrade -T`，失败不要强刷。恢复镜像不是常规升级包。原厂布局的迁移应另按上游对应机型文档核对。
- CI 验证镜像板型、根文件系统包清单与 SHA256；不能证明实机开机、OLT 注册或代理吞吐。
