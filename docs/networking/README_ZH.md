# HyprDesk 高级网络与抗审查研究

研究日期：2026 年 12 月 19 日。本文是设计规范，不代表当前 GPUI Kit 程序已实现 VPN 引擎。任何协议都不能保证绕过审查。

## 协议
- Hysteria 2 基于 QUIC/UDP，使用 TLS、认证和拥塞控制。Salamander 使用共享密钥混淆数据包；Gecko 是实验性的握手分片和填充。它们不能将被封锁的 UDP 转为 TCP。https://hy2.io/docs/developers/Protocol/ https://hy2.io/docs/advanced/Full-Client-Config/
- VLESS + REALITY 应通过兼容引擎实现，并校验 UUID、服务器/端口、flow、SNI/server name、public key、short ID、fingerprint 和 transport。REALITY 不是通用 TLS 开关。https://singbox.ai/wiki/configuration/shared/tls/index.html
- AmneziaWG 必须按版本支持；1.5、2.0、3.1 不应默认视为相同。客户端和服务器需兼容，官方文档推荐迁移到 3.1。https://docs.amnezia.org/documentation/amnezia-wg/ https://docs.amnezia.org/documentation/instructions/new-amneziawg-selfhosted/
- MASQUE 包括 CONNECT-UDP（RFC 9298）、IP 代理（RFC 9484）、TCP 上的 HTTP/2 和 QUIC 上的 HTTP/3。能力取决于客户端和服务器。https://www.rfc-editor.org/rfc/rfc9298.html https://datatracker.ietf.org/doc/html/rfc9484 https://www.iana.org/assignments/masque

## DPI 威胁模型
过滤方式包括 IP/ASN、DNS、SNI/TLS 指纹、协议签名和主动探测、QUIC/UDP 封锁、包大小/时间分析、连接重置和静默丢包。不同 ISP 和时间的情况会变化，不应宣称伊朗、俄罗斯、中国存在固定的“最佳协议”。OONI 记录俄罗斯 TSPU 和 VPN 协议干扰，也说明测量存在不确定性及临时影响。https://ooni.org/post/2024-russia-report/

## NekoBox+ WARP/MASQUE detour 方案
社区教程：+ → Manual Settings → MASQUE；关闭 IPv6；需要 TCP 时启用 HTTP/2；设置 SNI；首次 bootstrap 临时选用可用 Profile detour；连接并验证 IP；随后编辑并将 detour 设为 Direct，再测试。https://4pda.to/forum/index.php?showtopic=1121122&st=2140
这不是规范 MASQUE 配置，也不保证成功：
- H2 使用 TCP，H3 使用 QUIC/UDP；客户端和服务器均支持 H2 才有效。
- detour 可能用于首次发现/注册；Direct 后必须确认连接可独立工作。
- SNI 是 TLS 主机名，不是万能绕过参数，需与服务端和实现一致。
- 单配置关闭 IPv6 不等于系统级防泄漏。测试 DNS、路由、IPv6、UDP 和重连，不要只看出口 IP。
- Cloudflare 表示 WARP 不提供匿名性，也不是用于伪装成其他国家。https://developers.cloudflare.com/warp-client/warp-modes/

## AetherST
其文档列出 MASQUE H3/H2、WireGuard、Gool（嵌套 WG）、网关扫描、DNS/路由、上游 SOCKS/HTTP 和 HEV 用户态 SOCKS5 隧道。https://immaghzbad.github.io/AetherST/ https://github.com/immaghzbad/AetherST
在审计源码、许可证、发布签名、依赖、隐私和平台支持前，不应视为可信依赖。抗 DPI 是项目声明，不是通用保证。SOCKS 代理不等于系统 TUN。

## Linux 架构
GPUI Kit → 配置存储/导入 → 版本化引擎适配器 → DNS/路由监控 → 小型可审计特权 helper → TUN、策略路由、nftables 和 Linux DNS。建议复用成熟引擎（如 sing-box），不要重新实现加密协议。

Proxy 模式提供本地 SOCKS5/HTTP，只影响支持代理的应用。Global/TUN 让系统流量通过一个引擎，需要管理接口、路由、DNS 和防火墙。强制只允许一个系统 TUN；其他配置只能作为本地代理。

规则支持域名、IP/CIDR、端口、协议、应用（若支持）、接口和优先级；动作 Proxy、Direct、Block、DNS override。Global 模式必须防止 DNS 直接回退。IPv6 应通过隧道、在受管接口明确关闭，或 fail-closed 阻断。

Kill switch 应在隧道启动前安装，并在断开/崩溃时阻止泄漏，仅允许用户明确选择的 loopback/LAN 和严格限定的 bootstrap endpoint。修改 firewall/route/DNS 前要备份、验证、dry-run、记录并可回滚；不能悄悄覆盖用户设置。

Global 按钮显示真实状态：Proxy ON、Global ON、Connecting、Reconnecting、Fail-closed、DNS degraded、Leak test failed、Disconnected，并显示配置/引擎/interface。绿色图标不代表无泄漏。

## 验收测试
配置导入导出保留协议字段；原生配置验证先于系统变更；仅一个 TUN；崩溃 kill-switch；DNS 路由验证；IPv4/IPv6/DNS/UDP/TCP/proxy chain/suspend/reconnect 测试；诚实显示不支持功能；四语言完整指南。

## 参考
Hysteria https://hy2.io/docs/developers/Protocol/ · REALITY https://singbox.ai/wiki/configuration/shared/tls/index.html · AmneziaWG https://docs.amnezia.org/documentation/amnezia-wg/ · MASQUE https://www.iana.org/assignments/masque · RFC 9298 https://www.rfc-editor.org/rfc/rfc9298.html · RFC 9484 https://datatracker.ietf.org/doc/html/rfc9484 · DNS sing-box https://singbox.ai/wiki/configuration/dns/index.html · TUN DNS https://sing-box.sagernet.org/configuration/inbound/tun/ · OONI https://ooni.org/post/2024-russia-report/ · WARP https://developers.cloudflare.com/warp-client/warp-modes/ · NekoBox+ https://4pda.to/forum/index.php?showtopic=1121122&st=2140 · AetherST https://immaghzbad.github.io/AetherST/
