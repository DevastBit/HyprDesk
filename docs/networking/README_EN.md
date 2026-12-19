# Advanced Networking & Anti-Censorship Research

Research snapshot: 19 Dec 2026. This is a design specification, not a claim the current GPUI Kit app already implements a VPN engine. No protocol guarantees censorship circumvention.

## Protocols
- Hysteria 2: QUIC over UDP, TLS/authentication/congestion control. Salamander scrambles packets using a shared key; Gecko is experimental handshake fragmentation/padding. Neither converts UDP to TCP, so total UDP blocking still prevents this transport. Docs: https://hy2.io/docs/developers/Protocol/ and https://hy2.io/docs/advanced/Full-Client-Config/
- VLESS + REALITY: use a compatible core; validate UUID, endpoint, flow, server-name/SNI, public key, short ID, fingerprint and transport. REALITY is not a generic TLS toggle. https://singbox.ai/wiki/configuration/shared/tls/index.html
- AmneziaWG: version-aware support is essential; 1.5, 2.0 and 3.1 must not be treated as identical. Preserve protocol-specific fields and require compatible server/client versions. Amnezia currently recommends migration to 3.1: https://docs.amnezia.org/documentation/amnezia-wg/ and https://docs.amnezia.org/documentation/instructions/new-amneziawg-selfhosted/
- MASQUE is a family, not one protocol: CONNECT-UDP RFC 9298, IP proxying RFC 9484, HTTP/2 over TCP or HTTP/3 over QUIC. Client/server capability and authentication determine support. https://www.rfc-editor.org/rfc/rfc9298.html https://datatracker.ietf.org/doc/html/rfc9484 https://www.iana.org/assignments/masque

## DPI threat model
Possible filtering: IP/ASN blocks, DNS poisoning, SNI/TLS fingerprints, protocol signatures and active probes, QUIC/UDP blocking, packet size/timing analysis, resets, rate limits and silent drops. Conditions vary by ISP, region and time; avoid static “best protocol for Iran/Russia/China” claims. OONI documents Russian TSPU and VPN protocol interference, but also notes measurement uncertainty and temporary collateral effects: https://ooni.org/post/2024-russia-report/

## NekoBox+ WARP/MASQUE detour method
Community guide: + → Manual Settings → MASQUE; IPv6 off; enable HTTP/2 if TCP carrier is needed; configure SNI; temporarily select a working profile as Profile detour for initial bootstrap; connect and verify; then edit detour to Direct and retest. Source: https://4pda.to/forum/index.php?showtopic=1121122&st=2140
This is community advice, not a normative MASQUE recipe:
- H2 is TCP, H3 is QUIC/UDP; H2 works only when client and server path support it.
- Detour may bootstrap discovery/registration; independent direct operation must be rechecked.
- SNI is a TLS hostname, not a magic bypass parameter; it must match implementation/server behavior.
- Profile IPv6 off is not system-wide leak protection. Test DNS, routes, IPv6, UDP and reconnect, not only displayed exit IP.
- Cloudflare says WARP is not anonymity and is not designed to make users appear in another country: https://developers.cloudflare.com/warp-client/warp-modes/

## AetherST assessment
Its published docs describe MASQUE H3/H2, WireGuard, Gool (nested WG), gateway scans, DNS/routing, upstream SOCKS/HTTP and HEV user-space SOCKS5 tunnel. https://immaghzbad.github.io/AetherST/ https://github.com/immaghzbad/AetherST
Treat it as an external reference until source, licenses, release signatures, dependencies, privacy and platform support are audited. DPI resistance is a project claim, not a universal guarantee. SOCKS proxy mode is not system TUN; system routing needs TUN or privileged route/firewall integration.

## HyprDesk design
GPUI Kit UI → profile store/import → versioned engine adapter → connection/DNS/route monitor → small auditable privileged helper → Linux TUN, policy routing, nftables and DNS. Prefer an established engine such as sing-box over reimplementing crypto/protocols.

Proxy mode exposes local SOCKS5/HTTP and only affects proxy-aware apps. Global/TUN routes system traffic through one selected engine and needs interface/routes/DNS/firewall management. Enforce one active system TUN owner; other profiles may remain local proxies only.

Routing rules should match domains, IP/CIDR, ports, protocol, app/process (if supported), interface and priority. Actions: proxy by profile, direct, block, DNS override. DNS supports per-domain resolver selection; global mode must prevent direct fallback. IPv6 must be tunneled, explicitly disabled on managed interfaces, or blocked fail-closed.

Leak protection: install kill-switch rules before tunnel start; on disconnect/crash block traffic except explicit loopback/LAN and narrowly scoped endpoint bootstrap. Do not allow broad bypass. Back up firewall/routes/DNS, validate, dry-run, log and rollback. Never silently overwrite user NetworkManager/firewall settings.

Global button states must be truthful: Proxy ON, Global ON, Connecting, Reconnecting, Fail-closed, DNS degraded, Leak test failed, Disconnected. Show active profile/engine/interface; a green icon is not proof of leak-free operation.

## Acceptance tests
Profile import/export preserves protocol fields; native config validation before system changes; exactly one system TUN; kill-switch outage/crash test; DNS resolver verification; IPv4/IPv6/DNS/UDP/TCP/proxy-chain/suspend/reconnect tests; unsupported features reported honestly; docs cover installation, profile setup, routing, DNS, leak tests and troubleshooting in four languages.

## References
Hysteria: https://hy2.io/docs/developers/Protocol/ · REALITY: https://singbox.ai/wiki/configuration/shared/tls/index.html · AmneziaWG: https://docs.amnezia.org/documentation/amnezia-wg/ · MASQUE: https://www.iana.org/assignments/masque · RFC 9298: https://www.rfc-editor.org/rfc/rfc9298.html · RFC 9484: https://datatracker.ietf.org/doc/html/rfc9484 · sing-box DNS: https://singbox.ai/wiki/configuration/dns/index.html · TUN DNS: https://sing-box.sagernet.org/configuration/inbound/tun/ · OONI: https://ooni.org/post/2024-russia-report/ · WARP: https://developers.cloudflare.com/warp-client/warp-modes/ · NekoBox+: https://4pda.to/forum/index.php?showtopic=1121122&st=2140 · AetherST: https://immaghzbad.github.io/AetherST/
