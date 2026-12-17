# PonWrt CI — Nokia XG-040G TF / MF UBI

本分支基于 Kahen/PonWrt-CI-UBI 的设备发现、feeds 锁定及校验，独立构建两个 PonWrt UBI 机型：

| 机型 | 上游目标 | 上游设备标识 |
| --- | --- | --- |
| XG-040G-TF | `airoha/an7581` | `nokia_xg-040g-tf-ubi` |
| XG-040G-MF | `airoha/an7583` | `nokia_xg-040g-mf-ubi` |

手动运行 `.github/workflows/build.yml`。默认锁定到本次核对的 PonWrt 源码版本 `f6977f2947eb355b106470354feae3d14868fbdd`，CI 上游为 `3fcf6df61f7322c4d5eae9dd139a6e24bad679eb`。仅 Argon 精简版：保留 PON、Argon、MosDNS、tc-full/nlbwmon、Lucky、SSH Tunnel、socat 和 WeChatPush；拒绝 OpenClash、Nikki 和 Mihomo。每个型号单独上传，只有对应板型的升级及恢复镜像用于交付；引导程序文件不用于常规升级。80 MiB 是 CI 的 FIT 上限，不是 NAND 保证。

## 刷机前

- 未经实机验证的构建，不用于家里主线路。保留本机原始 `bosa` 和 `ri`、当前网络设置和回退镜像；不要上传或共用本机光口数据。
- 先确认设备标签、`ubus call system board`、`cat /proc/mtd`、`ubinfo -a` 和引导链。只有当前布局已匹配，才使用对应的 `sysupgrade.itb`；运行 `sysupgrade -T`，失败不要强刷。恢复镜像不是常规升级包。原厂布局的迁移应另按上游对应机型文档核对。
- CI 验证镜像板型、根文件系统包清单与 SHA256；不能证明实机开机、OLT 注册或代理吞吐。

### XG-040G-MF OpenClash variant

The `nokia-mf-argon-openclash` branch builds only the Nokia XG-040G-MF
`airoha/an7583` all-in-UBI profile (`mf-openclash`). It keeps Argon and the
existing firmware packages, adds pinned OpenClash and its Mihomo core, and
does not include Nikki. Fresh firmware ships with OpenClash disabled. If
retaining configuration across an upgrade, check old proxy settings before
booting the service. This is not an original-layout or TF image.
