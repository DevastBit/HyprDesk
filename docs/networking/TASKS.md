# Networking Feature Roadmap

Research and four-language guides live in docs/networking/README_{EN,FA,RU,ZH}.md.

## P0: Secure foundations
- [ ] N001 Engine adapter abstraction and engine version/capability probing
- [ ] N002 Profile data model with secret redaction, safe permissions and import/export
- [ ] N003 Engine-native config validation and profile round-trip tests
- [ ] N004 Decide supported engine (evaluate sing-box licensing/build packaging before adoption)
- [ ] N005 Privileged helper design, threat model, audit log, dry-run and rollback
- [ ] N006 Proxy/TUN scope shown clearly; never claim system-wide coverage for local proxy mode

## P1: Protocol profiles
- [ ] N010 Hysteria 2 URI/JSON import, fields and native validation
- [ ] N011 VLESS + REALITY profile import and validation
- [ ] N012 AmneziaWG version-aware import/configuration (1.5/2.0/3.1 compatibility)
- [ ] N013 MASQUE profile and carrier capabilities (H2/TCP vs H3/QUIC)
- [ ] N014 External engine feature matrix; unsupported fields visible, not silently discarded

## P2: Routing and DNS
- [ ] N020 Domain/IP/CIDR/port/protocol/app/interface rules with priority
- [ ] N021 Rule actions: proxy instance, direct, block, custom DNS
- [ ] N022 Per-rule/per-domain resolver selection and DNS-over-tunnel
- [ ] N023 DNS leak test and prevent direct fallback in Global mode
- [ ] N024 IPv6 tunnel/explicit disable/fail-closed policy and verification

## P3: System tunnel / leak protection
- [ ] N030 Exactly one active system TUN owner
- [ ] N031 Proxy-only profiles may coexist but cannot take system TUN
- [ ] N032 Kill switch before tunnel start; disconnect/crash fail-closed
- [ ] N033 Narrow endpoint bootstrap exceptions; no broad bypass rules
- [ ] N034 Transactional switch: stop, policy install, start, health test, rollback
- [ ] N035 IPv4/IPv6/DNS/UDP/TCP/reconnect/suspend/resume/crash test suite
- [ ] N036 Global button state/scope and active engine/profile/interface indicators

## P4: Research and documentation
- [x] N040 Research Hysteria2, REALITY, AmneziaWG, MASQUE, DPI caveats
- [x] N041 Assess NekoBox+ WARP MASQUE detour method with caveats
- [x] N042 Assess AetherST documentation and architecture claims
- [x] N043 Create networking guides in English, Persian, Russian and Chinese
- [ ] N044 Add tested screenshots and distro-specific installation/use instructions
- [ ] N045 Re-review protocol versions, links and censorship measurements each release

## Safety / definition of done
No protocol is described as guaranteed to bypass filtering. No “connected” status without engine health and route checks. System firewall/DNS/routes are backed up and reversible. Secret values never appear in logs or diagnostics. Test on a disposable VM and real Arch/Hyprland environment before release.
