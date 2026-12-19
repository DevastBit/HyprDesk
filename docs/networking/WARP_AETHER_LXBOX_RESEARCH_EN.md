# Deep Research: Cloudflare WARP, Aether Android and L×Box for HyprDesk

**Status:** architecture/design research, not a claim that the VPN engine or WARP has been implemented in HyprDesk.  
**Review date:** 2026-12-19. Upstream capabilities and versions can change.

## Executive decision

These projects solve different problems:
- **Aether Android** is a specialized Cloudflare WARP client and route-discovery/tactics system for difficult networks. Its differentiators are endpoint discovery, Smart Auto, multiple carriers and an Android pipeline that internally bridges VPN packets into its engine.
- **L×Box** is a general sing-box Android client. WARP is one outbound among VLESS/REALITY, Hysteria2, TUIC, AmneziaWG, XHTTP, routing, DNS, multi-hop and monitoring.
- **Initial HyprDesk recommendation:** use a versioned engine adapter with sing-box as the multi-protocol foundation; expose WARP/MASQUE as a real outbound/profile, then separately evaluate an Aether-like Smart Route layer. Evaluate Aether as a Linux engine only after confirming its Linux build, stable CLI/API, TUN/proxy model and license. Do not port Android UI or Android VPNService directly into the Linux desktop app.
- L×Box is an Android application plus a sing-box fork; its Android UI is not a reusable native Linux desktop component. Evaluate the core, patches, build/release and licensing separately.

## What Cloudflare WARP actually does

WARP creates an encrypted tunnel from a device to Cloudflare's network, which then routes traffic to internet destinations. It is **not a personal server, a country-select exit service, or an anonymity network**. Cloudflare explicitly says WARP is not designed to provide anonymity or to make users appear to access from another country. Its value is the tunnel and routing through Cloudflare, not a universal guarantee against censorship or destination-side restrictions.

Consumer WARP is distinct from Cloudflare Zero Trust/Cloudflare One. Zero Trust may add organization policies, Gateway, device posture, and private-network routing. The app should model consumer registration, Zero Trust enrollment, credentials, DNS and profiles separately. Official WARP modes include DNS-only and Traffic+DNS. The current official client supports MASQUE by default and WireGuard as an alternative. Sources: [WARP modes](https://developers.cloudflare.com/warp-client/warp-modes/), [Cloudflare One Client](https://developers.cloudflare.com/cloudflare-one/team-and-resources/devices/cloudflare-one-client/).

## Aether Android — architecture and capabilities

Repository: [QW-AI-Code/Aether](https://github.com/QW-AI-Code/Aether)  
Engine guide: [Aether engine docs](https://github.com/QW-AI-Code/Aether/tree/main/native/aether/Docs)  
Security: [Audit 1.2.2](https://github.com/QW-AI-Code/Aether/blob/main/docs/SECURITY_AUDIT_1.2.2.md), [Audit 1.2.3](https://github.com/QW-AI-Code/Aether/blob/main/docs/SECURITY_AUDIT_1.2.3.md)  
Main repo license: AGPL-3.0-or-later; dependencies retain their own licenses.

### Android pipeline

Documented pipeline:
`Android VPN/TUN → hev-socks5-tunnel → localhost SOCKS5 → Aether engine → Cloudflare WARP`

Android VPNService captures device packets; HEV bridges them into the engine's local SOCKS5 proxy. **The Aether engine by itself exposes a local SOCKS5 proxy; the Android app and HEV make it a full-device VPN.** This is an architectural pattern, not a drop-in Linux implementation: Android VPNService and its permissions do not map directly to Linux desktop environments.

### Engine and transports

Aether docs/releases describe:
- MASQUE over HTTP/3 (QUIC/UDP)
- MASQUE over HTTP/2 (TCP carrier where supported)
- WireGuard
- Gool: WireGuard inside MASQUE for a different hop/exit
- Nested WireGuard / selected chains
- Endpoint discovery with data-plane validation, not merely a successful handshake
- upstream proxy, routing, DNS, and Android modes involving Tor/Psiphon/Lantern in some versions

These are repository/version capabilities, not a promise that every mode exists in a Linux build or CLI. Verify each against the exact core version and platform build.

### Smart Auto and endpoint selection

Aether route discovery tests actual traffic. Recent release notes describe racing WireGuard and MASQUE lanes, proving a route with data-plane traffic, measuring latency/download/upload and overhead-aware ranking, retaining per-network outcomes, and adapting carrier order to network conditions. This is more robust than selecting the lowest-ping IP.

Adaptable design for HyprDesk:
1. Classify the network using non-sensitive features (interface type, DNS/route state, captive portal, IPv4/IPv6 reachability).
2. Probe a bounded candidate set with rate limits and timeouts.
3. Do not treat handshake success alone as a working route; run a real data-plane request through the tunnel.
4. Rank proven paths by RTT, short throughput test, loss, overhead and connection time.
5. Cache success/failure per network; cache should reorder attempts, not permanently trust a route.
6. Make scans cancellable, bounded in time/data, and redact diagnostics.

Privacy review should disclose which IPs are probed, request count, duration, logs and telemetry. Release notes/audits are project self-reports and should be verified separately through source, reproducible builds and runtime behavior.

### Aether settings worth modeling

| Group | Setting | Practical meaning / risk |
|---|---|---|
| Protocol | Smart / MASQUE / WireGuard / Gool / MASQUE×2 | Smart auto-select; manual modes aid debugging. Gool/multi-hop changes latency, overhead and exit path. |
| Scan | Turbo / Balanced / Thorough / Stealth / Ironclad | Probe speed/depth/traffic. Preset names are not DPI guarantees. |
| Endpoint | Auto, manual endpoint, scan range | Manual is advanced-only; stale/wrong endpoints fail. |
| IP family | IPv4 / IPv6 / both | Endpoint address family; not equivalent to system traffic IPv6 policy. |
| Noize | Off / Light / Firewall / Balanced / GFW / Aggressive | Padding/reshaping to reduce fingerprinting; CPU/traffic/latency cost and uncertain efficacy. Labels are not guarantees. |
| MASQUE carrier | H3/QUIC, H2/TCP | H3 usually uses UDP; H2 can help UDP-blocked networks only when engine/server support it. |
| TLS | fragmentation, ECH | Changes ClientHello delivery/visibility; ECH depends on DNS/config and endpoint support. Keep optional and diagnosable. |
| Tunnel | MTU, keepalive, reconnect | Lower MTU may help fragmentation but hurt throughput; keepalive affects stability and resource use. |
| Route | app split tunnel, domain/IP rules | Exceptions must agree with DNS/IPv6; Android app lists do not equal Linux process routing. |
| Safety | kill switch, IPv6 leak protection | Must be enforced by routes/firewall, not just a UI toggle. |
| Proxy | local proxy mode | Only proxy-aware apps; not system VPN. |
| Sharing | Wi-Fi/hotspot HTTP/SOCKS/PAC | Local gateway; auth, LAN exposure, firewall and stop behavior matter. |
| Zero Trust | org enrollment, service token/e-mail/enrollment | Keep separate from consumer WARP; never store tokens in argv/log/plain config. |
| Diagnostics | core log level, encrypted local logs | Redact secrets/IPs/tokens; cap verbose logs. |

### Security and audit interpretation

Aether 1.2.2 audit says tunnel private keys are generated inside the engine, standard TLS certificate/hostname validation remains, and in-app updating was removed. The repository also documents a public/known CI signing keystore as an accepted trade-off. This is a project-authored audit, not an independent third-party certification.

Audit 1.2.3 reports 88/100 with a defined Android wrapper/core-upgrade scope. Treat it as useful input, not proof. Verify:
- Separate public CI test signing key from a private release key.
- Preserve dependency/license/security notices.
- Review upstream engine, APK, reproducible build, hashes and update channel.
- Removing auto-update does not itself ensure security; secure, verifiable manual updates are needed.
- Redact engine logs, Zero Trust secrets, registration identity and private keys from diagnostics/crash reports.

## L×Box — architecture and strengths

Repository: [Leadaxe/LxBox](https://github.com/Leadaxe/LxBox)  
Docs: [Architecture](https://github.com/Leadaxe/LxBox/tree/main/docs), [Protocols](https://github.com/Leadaxe/LxBox/blob/main/docs/PROTOCOLS.md), [Kernel](https://github.com/Leadaxe/LxBox/blob/main/docs/KERNEL.md)  
App license: GPL-3.0; sing-box and its fork are GPLv3-based. Binary distribution/source and dependency obligations must be reviewed.

### Core

L×Box uses sing-box-lx, not merely upstream sing-box JSON. Its fork lists extensions such as AmneziaWG 2.0, native XHTTP, PQ VLESS, DNS groups, round-robin balancing, idle suspend, MASQUE/CONNECT-IP outbound and crash/OOM reporting. Core is pinned; an AAR is fetched from fork releases and SHA256-checked. Pinning reduces version drift but creates trust in the fork maintainer and release artifacts.

Core control uses libbox CommandClient rather than an exposed Clash API port. This is a good pattern for HyprDesk: **restricted local IPC, no unnecessary HTTP control panel or LAN control port.**

### WARP in L×Box

WARP/MASQUE is a sing-box-lx outbound that can coexist with other outbounds in a config graph, route rules, detours, DNS, urltest/select, balancing and chains. L×Box also handles subscription, URI, JSON, config-file and node-list import.

This suggests WARP should not be designed as a separate VPN that bypasses routing architecture. Model it as an outbound/profile in the engine graph, while Proxy/TUN scope is managed by the same engine.

### Protocol and version claims

The README/PROTOCOLS list VLESS/REALITY/XHTTP, ML-KEM-768, VMess, Trojan, Shadowsocks, Hysteria2, TUIC, Naïve, AnyTLS, SSH, SOCKS, WireGuard, AmneziaWG 1.x/2.0, MASQUE and Tailscale. Support depends on fork/core version and build tags; do not expose a protocol in HyprDesk UI until a real profile is tested and engine validation confirms support.

### UI/workflows to borrow

- one-tap WARP plus expert mode
- smart paste/import with format detection and preview
- subscriptions and body cache; disable without deleting
- config graph, tag allocation and detour policy
- typed validation errors for dangling refs and selector/urltest issues
- per-app/domain/IP routing and DNS controls
- connection inspector and traffic counters
- latency/speed testing and automatic selector
- expert JSON editor with validation and diff before apply
- diagnostics without an open control port
- core pin, hash verification, build stamp and crash reporting

## Aether vs L×Box

| Criterion | Aether Android | L×Box |
|---|---|---|
| Focus | WARP for difficult networks | Multi-protocol client |
| Core | Aether engine + Android wrapper + HEV | sing-box-lx fork + libbox |
| Smart endpoint discovery | Core differentiator | More selector/urltest and node management |
| WARP | Specialized transport/tactics | MASQUE/WARP outbound in config |
| Protocol breadth | WARP + modes/chains + custom Xray in Android | Broad, core-centric |
| UI | Android Material You | Android app and profile workflows |
| Linux desktop fit | Engine/CLI needs separate feasibility check | Core may be evaluated with adapter/build; Android UI is not reusable |
| License | AGPL-3.0-or-later and dependency notices | GPL-3.0 and core/dependency obligations |
| Risk | Engine/platform API and Smart/anti-DPI claims | Fork maintenance, release artifact and license compliance |

## Proposed HyprDesk WARP design

### 1. UI concepts

Network → WARP page:
- Connect/Disconnect with real status
- Mode: Smart / MASQUE / WireGuard / Gool only if engine supports it
- Consumer / Zero Trust
- Active carrier: H3/QUIC or H2/TCP
- Endpoint: Auto/Manual and scan range
- Last proven route and per-network profile
- RTT, loss, throughput, overhead, connect time
- proxy endpoint and TUN interface shown separately
- diagnostics, secret-free config export, reset profile

Expert settings in collapsible groups with tooltips:
Protocol; Discovery/Scan; Endpoint; IP family; Noize; MASQUE H2/H3; TLS Fragmentation; ECH; MTU; keepalive; reconnect; DNS; split routing; kill switch; IPv6 policy; proxy sharing; Zero Trust; logs.

### 2. Linux engine strategy

**Option A (recommended foundation): sing-box adapter**
- Configure a tested WARP/MASQUE outbound.
- Versioned profile/config schema.
- Source or controlled build, pin/hash/signature verification.
- Enable Aether-specific Smart Auto, Noize, Gool or ECH tactics only if engine capability is real.
- Validate before start; unsupported fields must warn/error, never silently disappear.

**Option B: Aether engine adapter**
- First confirm Linux build and stable CLI/IPC/API.
- SOCKS-only mode can be Proxy; Global requires Linux TUN/route integration or separate TUN adapter.
- Do not port Android wrapper/HEV without license and Linux design review.
- Separate Smart Auto scanner behind a testable interface.

**Option C: official native WARP client integration**
- Evaluate Cloudflare CLI/client as an external backend for registration/connection; version-aware CLI status/protocol control.
- Better official support; potentially limited custom endpoint scans, DPI tactics and profile graph embedding.
- Never let it and sing-box/Aether simultaneously own system routes.

### 3. Proxy vs Global

- **Proxy:** local SOCKS5/HTTP; only configured proxy-aware apps. Never claim system-wide coverage.
- **Global:** exactly one engine owns system TUN; routing, DNS, IPv6, firewall, kill switch, reconnect and crash recovery are one transaction.
- WARP can be an outbound in the engine; VLESS/Hysteria2 profiles can route through the same engine, but only one system TUN inbound.
- If engine lacks WARP outbound, show unavailable; do not fake a profile or add a competing second tunnel.

### 4. DNS and leak protection

- DNS routing must follow domain rules and active outbound.
- Global mode cannot report fully Connected without tunnel/controlled DNS.
- Prevent or explicitly warn about direct DNS fallback for tunneled domains.
- IPv6 must be tunneled, explicitly disabled on the managed interface, or fail-closed; profile-only toggles are insufficient.
- Leak tests cover IPv4 egress, IPv6, resolver, UDP/TCP, route table and disconnect behavior.
- Install kill switch before tunnel; fail-closed on disconnect/crash. Exceptions limited to endpoint bootstrap and user-approved loopback/LAN.
- Preserve existing NetworkManager/firewall configuration with transaction and rollback.

### 5. VPN sharing

Separate Linux feature:
- choose LAN interface and tunnel upstream
- HTTP/SOCKS5/PAC gateway and authentication
- bind to selected LAN interface, not 0.0.0.0 by default
- firewall rules, client list, bytes/active sessions, auto-stop
- explicit confirmation before exposing gateway
- hotspot management may require NetworkManager privileges and helper
- test that LAN clients cannot fall back to direct WAN

### 6. Proposed Smart Auto algorithm

- bounded candidate set with rate limits/timeouts
- staged carrier/tactic ladder: baseline → H2/TCP when UDP is blocked → fragmentation/obfuscation/ECH only when appropriate and supported
- require handshake + DNS + real tunneled request + route verification
- score connect time, RTT, loss, throughput, overhead, CPU, stability and DNS success
- per-network memory; user can manually lock route
- do not claim definite DPI diagnosis; report probes and probable failure signals
- aggressive mode explains traffic/CPU/latency, asks confirmation and caps scans
- diagnostics record tactic sequence/reason codes, not credentials/private keys

## Implementation phases

### W0 — audit and feasibility
- Aether Android source, engine CLI/API, Linux build, HEV dependency and licenses
- L×Box architecture/kernel/config builder/PROTOCOLS and fork delta
- Cloudflare consumer vs Zero Trust registration/identity
- sing-box native MASQUE/WARP behavior, H2/H3 and current version
- license matrix and reproducible-build policy

### W1 — core abstraction
- EngineAdapter, capabilities, health/status, start/stop/reload, validation, logs, config export
- WARP profile schema + encrypted secret storage + import/export
- version pinning, SHA256/signature verification and engine crash/restart
- GPUI basic WARP page and real connection state

### W2 — Proxy mode
- WARP MASQUE/WireGuard profile and local SOCKS/HTTP
- proxy setup guidance for apps
- endpoint scan and measured route selection, cancel/timeout/cache
- DNS health test and diagnostics

### W3 — System TUN / Global
- one TUN owner
- helper privilege boundary, policy routing/nftables
- DNS, IPv6, kill switch, rollback, crash/disconnect handling
- transactional Proxy ↔ Global switch
- VM and Arch test matrix

### W4 — Expert anti-DPI features
- H2/TCP fallback, TLS fragmentation, ECH and Noize only with core support
- per-network Smart Auto, tactic scoring, manual endpoint
- explicit capability matrix and unsupported states
- CPU/RAM/latency benchmarks and privacy review

### W5 — Advanced routing/share
- domain/IP/CIDR/port/app/interface rules, priorities, Direct/Proxy/Block/DNS
- Zero Trust enrollment
- local proxy sharing/hotspot
- live connection monitor, traffic/DNS counters, JSON editor, profile backup

## Acceptance criteria

- No decorative UI controls; each setting derives from engine capability and validation.
- Exactly one active system TUN; local proxies may coexist.
- Proxy and Global scope are explicit in UI/docs.
- Connection state is based on real health and route/DNS checks.
- Kill-switch and IPv6/DNS leak tests pass disconnect, crash, suspend/resume and network-switch scenarios.
- Configs/logs redact secrets; secure file permissions.
- Import/export round-trip; unknown fields preserved or warned.
- Engine update is pinned, hash-verified and rollbackable.
- License notices/source obligations comply with AGPL/GPL.
- VM and real Arch/Hyprland tests; RAM/CPU/network behavior documented.
- Anti-DPI and endpoint discovery are probabilistic/network-specific, not universal bypass promises.

## Primary sources

- [Aether Android repo](https://github.com/QW-AI-Code/Aether/)
- [Aether engine docs](https://github.com/QW-AI-Code/Aether/tree/main/native/aether/Docs)
- [Aether audit 1.2.2](https://github.com/QW-AI-Code/Aether/blob/main/docs/SECURITY_AUDIT_1.2.2.md)
- [Aether audit 1.2.3](https://github.com/QW-AI-Code/Aether/blob/main/docs/SECURITY_AUDIT_1.2.3.md)
- [Aether releases](https://github.com/QW-AI-Code/Aether/releases)
- [L×Box repo](https://github.com/Leadaxe/LxBox)
- [L×Box architecture/kernel docs](https://github.com/Leadaxe/LxBox/tree/main/docs)
- [L×Box protocol matrix](https://github.com/Leadaxe/LxBox/blob/main/docs/PROTOCOLS.md)
- [L×Box license](https://github.com/Leadaxe/LxBox/blob/main/LICENSE)
- [Cloudflare WARP modes](https://developers.cloudflare.com/warp-client/warp-modes/)
- [Cloudflare Linux WARP client](https://developers.cloudflare.com/warp-client/get-started/linux/)
- [Cloudflare One architecture](https://developers.cloudflare.com/cloudflare-one/team-and-resources/devices/cloudflare-one-client/configure/route-traffic/client-architecture/)
- [Cloudflare VPN coexistence](https://developers.cloudflare.com/cloudflare-one/team-and-resources/devices/cloudflare-one-client/deployment/vpn/)
- [sing-box](https://github.com/SagerNet/sing-box)
