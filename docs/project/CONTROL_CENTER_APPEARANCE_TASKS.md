# Control Center & Unified Appearance — Implementation Task Specification

This file is the detailed, authoritative checklist for the requested macOS-inspired Control Center, Wi-Fi settings panel and system-wide appearance coordination in HyprDesk. Do not mark a task complete merely because a UI placeholder exists or code compiles. Require real provider behavior and acceptance evidence.

## Non-negotiable constraints

- [ ] C-001 GPUI Kit / GPUI only. No GTK, GLib, GIO, GDK, GObject, Qt, WebView, browser UI or alternate widget toolkit.
- [ ] C-002 No automatic or mandatory installation of additional Arch packages. Discover optional commands, services and portals at runtime; explain unavailable providers in the UI.
- [ ] C-003 No fabricated state or demo data. Real data or an explicit Loading / Not available / Unsupported / Permission denied / Error state.
- [ ] C-004 System calls, D-Bus requests, scans and blocking I/O run off the GPUI foreground/UI thread; add timeout, cancellation/debounce where practical and actionable error messages.
- [ ] C-005 Avoid shell interpolation. Validate parameters and use argument arrays or D-Bus methods.
- [ ] C-006 Keep Hyprland and Noctalia as the existing compositor/shell. HyprDesk must not silently replace their panel, dock, configuration or theme.
- [ ] C-007 Settings/config writes must be explicit, schema-validated, backed up when applicable and reversible. Never store Wi-Fi secrets in HyprDesk config/logs.
- [ ] C-008 Use GPUI semantic theme tokens across every view, popup, control, title bar, sidebar, disabled/hover/focus/error state.
- [ ] C-009 Maintain keyboard navigation, focus indication, readable contrast, scaling/resizing and accessible labels.
- [ ] C-010 Update task board, roadmap, architecture, user docs and tests as implementation progresses.

## 1. Control Center structure and module catalog

- [ ] CC-001 Add dedicated Control Center page/navigation and an overview layout modeled on macOS Ventura Control Center, adapted to Linux/Hyprland.
- [ ] CC-002 Organize catalog in three groups: Control Center Modules, Other Modules, Menu Bar Only.
- [ ] CC-003 Control Center Modules: Wi-Fi, Bluetooth, AirDrop-inspired sharing, Focus/Do Not Disturb, Stage Manager-inspired workspace focus, Screen Mirroring, Display, Sound, Now Playing.
- [ ] CC-004 Other Modules: Accessibility Shortcuts, Battery, Hearing/audio accessibility, Fast User Switching, Keyboard Brightness.
- [ ] CC-005 Menu Bar Only catalog: Clock, Spotlight-like search, Siri/voice assistant, Time Machine/backup status, VPN.
- [ ] CC-006 Linux equivalents must be named honestly. Apple-only functions (AirDrop, True Tone, Siri, Time Machine, Stage Manager) must be marked Not applicable/Unsupported unless a real Linux provider/equivalent is implemented; never claim compatibility.
- [ ] CC-007 Add per-module visibility, enable/disable, order, pin/favorite and placement preferences only where the Linux shell/provider supports them; persist in versioned HyprDesk config.
- [ ] CC-008 Add category filters, search, reset-to-default, detail/expand affordance, and real status/source/backend indicator.
- [ ] CC-009 Disable unavailable controls with explanation and offer system-settings handoff where suitable.
- [ ] CC-010 Tests for catalog completeness, ordering, persistence, malformed config, unsupported providers and state rendering.

## 2. Wi-Fi module and dedicated settings panel (UTokyo macOS guide Step 1 reference)

- [ ] WIFI-001 Overview tile shows actual Wi-Fi radio enabled state, connection state, current SSID and signal/security details when provider supplies them.
- [ ] WIFI-002 Master switch performs real radio enable/disable using a supported NetworkManager provider (D-Bus or nmcli detected at runtime); no local-only fake toggle.
- [ ] WIFI-003 Dedicated detail panel includes Wi-Fi icon/title, master toggle, connected network summary, available SSID list, signal strength, security badge, refresh, connect/disconnect, loading/empty/error states.
- [x] WIFI-004 Scan and list visible networks and saved profiles from NetworkManager; manual refresh only. [ ] Scan debounce and explicit scan lifecycle.
- [ ] WIFI-005 Connect to selected SSID through secure system-supported flow. Never log, persist or expose plaintext password; if secure secret handling or enterprise authentication cannot be guaranteed, delegate to system settings.
- [x] WIFI-006 Activate first saved NetworkManager profile, reporting failure and reading device state back. [ ] Selected-profile disconnect and reconnect UI.
- [ ] WIFI-007 Handle no adapter, radio off, no SSIDs, scanning, connecting, authentication error, connected, disconnected, permission denial and NetworkManager unavailable.
- [ ] WIFI-008 Add “Open Network Settings” fallback and display backend/source information.
- [ ] WIFI-009 Provider parsers and state transitions covered by unit tests; real target Arch + NetworkManager integration test required.
- [ ] WIFI-010 Reference mapping: UTokyo macOS Wi-Fi guide Step 1 = System Settings → Wi-Fi → enable toggle. Recreate the interaction pattern in a Linux-native UI, not Apple-specific settings text.

## 3. Bluetooth\n\nImplemented: BlueZ adapter power/status and paired-device inventory, discovery on/off, connect/disconnect for first paired device. Remaining items include a proper device picker, connected-state tracking, forget/pair workflow, and runtime integration tests.

- [ ] BT-001 Detect BlueZ adapter, power and connection state.
- [x] BT-002 Real Bluetooth radio toggle and paired-device list via BlueZ; connected-state detail is still limited by current CLI parsing.
- [x] BT-003 Paired-device connect/disconnect action for the first listed device using validated address and argv-safe BlueZ command. [ ] Per-device chooser, connected-state display, forget confirmation.
- [ ] BT-004 Pairing only through a supported secure agent/backend; otherwise open system settings.
- [ ] BT-005 No adapter/service, permission, pairing and disconnected states.
- [ ] BT-006 Provider parsing tests and target runtime test.

## 4. Sharing / AirDrop-inspired

- [ ] SHARE-001 Define a secure Linux-native nearby-sharing provider; explicitly state AirDrop itself is Apple-only.
- [ ] SHARE-002 Document provider, trust model, firewall/network exposure and threat analysis before coding transfer.
- [ ] SHARE-003 Peer consent, send/receive confirmation, destination selection, progress/cancel and transfer result.
- [ ] SHARE-004 Keep disabled until security and real transfer tests pass.

## 5. Focus / Do Not Disturb

- [ ] FOCUS-001 Read actual notification daemon/D-Bus state if supported.
- [ ] FOCUS-002 Toggle DND only through a real backend; never simulate state.
- [ ] FOCUS-003 Explain daemon limitations and delegate to notification settings if unavailable.
- [ ] FOCUS-004 Test target notification daemon.

## 6. Stage Manager / Workspace Focus

- [ ] STAGE-001 Do not advertise Apple Stage Manager on Hyprland.
- [x] Basic workspace switching controls for numbered workspaces 1–5 using validated Hyprland dispatch API. [ ] Workspace Focus presets and real window rules.
- [ ] STAGE-003 Safe apply, preview, backup, restore and rollback.
- [ ] STAGE-004 Test workspace/window state transitions and restoration.

## 7. Screen Mirroring and Display

- [ ] DISPLAY-001 Read real monitor outputs, modes, resolution, refresh, scale, position and enabled state from Hyprland IPC/system APIs.
- [ ] DISPLAY-002 Wireless mirroring/casting only through detected compatible provider; distinguish it from ordinary multi-monitor setup and Apple AirPlay.
- [ ] DISPLAY-003 Brightness control only for detected supported backends (sysfs/brightnessctl/DDC/portal); safe range, debounce and error reporting.
- [ ] DISPLAY-004 Night Light/temperature controls only if real provider is detected.
- [ ] DISPLAY-005 True Tone is Apple-specific; show Not applicable on Linux.
- [ ] DISPLAY-006 Link to system display settings when feature/provider unavailable.
- [ ] DISPLAY-007 Test monitor parsing, missing brightness devices and provider bounds.

## 8. Sound and Now Playing

- [ ] SOUND-001 Runtime-detect PipeWire/PulseAudio provider without requiring package installation.
- [ ] SOUND-002 Show actual output/input devices and defaults.
- [ ] SOUND-003 Working volume slider, mute, output/input selection and backend-confirmed state.
- [ ] SOUND-004 Input controls/levels only when real data is exposed.
- [ ] SOUND-005 MPRIS discovery and real Now Playing title/artist/album/artwork/status.
- [ ] SOUND-006 Play/pause/next/previous/seek only when player advertises capability.
- [ ] SOUND-007 Handle no service/player, multiple players, missing metadata, device removal and failed commands.
- [ ] SOUND-008 Provider/parser/capability tests and target integration tests.

## 9. Other Modules

- [ ] OTHER-001 Accessibility Shortcuts: discover supported Linux assistive services/actions or delegate to settings; clear state and feedback.
- [ ] OTHER-002 Battery: detect UPower/sysfs; show actual charge/state/time only when available; desktop with no battery = Not applicable, never dummy percentage.
- [ ] OTHER-003 Hearing: define Linux audio/accessibility equivalents; integrate only with real PipeWire/BlueZ/provider capability.
- [ ] OTHER-004 Fast User Switching: detect session/display-manager support and delegate safely; no privileged in-process switching.
- [ ] OTHER-005 Keyboard Brightness: detect writable backlight device and actual range; unsupported keyboard = Not available, no fake slider.
- [ ] OTHER-006 Tests for absent devices, unsupported services, permissions and valid ranges.

## 10. Menu Bar Only / Shell integrations

- [ ] BAR-001 Clock: provide Noctalia clock preferences/integration; avoid duplicate clock without opt-in.
- [ ] BAR-002 Spotlight: Linux search/launcher equivalent must be separately named and provider-backed.
- [ ] BAR-003 Siri: Apple-only; optionally link to configured voice assistant without calling it Siri.
- [ ] BAR-004 Time Machine: show backup status only from detected backup provider; do not imply Apple Time Machine.
- [ ] BAR-005 VPN: discover and control NetworkManager VPN only with safe real backend.
- [ ] BAR-006 Noctalia remains responsible for actual panel/tray rendering; HyprDesk may configure/link, not replace shell.

## 11. Unified System / Noctalia / HyprDesk appearance

- [ ] THEME-001 Replace boolean Light/Dark preference with System / Light / Dark mode; retain backward compatibility with existing light/dark preference file.
- [ ] THEME-002 System mode reads desktop color-scheme preference from XDG Desktop Portal Settings where available; optional gsettings provider may be used only as a detected fallback, not a GNOME assumption.
- [ ] THEME-003 HyprDesk uses detected system appearance on startup and responds live to preference changes without restart.
- [ ] THEME-004 GPUI semantic theme tokens drive all application surfaces, titlebar, sidebar, modules, dialogs, controls, text, borders, icons, hover/focus/disabled/selected/error states.
- [ ] THEME-005 If system preference cannot be read, keep last effective appearance and clearly report source/unknown state; do not silently claim System sync.
- [ ] THEME-006 Palette precedence documented and deterministic: user HyprDesk override > opted-in verified Noctalia palette > GPUI semantic defaults.
- [ ] THEME-007 Inspect current Noctalia theme/palette API/config before implementation; consume verified format only, never guess schema or write into Noctalia config without explicit user opt-in.
- [ ] THEME-008 Distinguish mode sync (Light/Dark) from exact palette sync (accent/background/surface/text); exact color following only when source exports those values.
- [ ] THEME-009 Add accent/palette editor, preview, schema validation and persistence if supported by GPUI Kit.
- [ ] THEME-010 HyprDesk theme changes must not silently alter global GTK/system theme or other apps. System sync is read-only unless a separate explicit supported system action exists.
- [ ] THEME-011 Avoid polling loops; use portal/D-Bus change notifications or modest fallback refresh.
- [ ] THEME-012 Test System/Light/Dark, startup, live updates, persistence, invalid config, portal absent, Noctalia absent, precedence and source loss.
- [ ] THEME-013 Visual audit every page in light/dark and high-contrast/disabled/focus/hover/pressed/error/empty states.

## 12. Documentation and release acceptance

- [ ] DOC-001 Architecture: module-provider abstraction, optional system backends, async execution and failure model.
- [ ] DOC-002 Feature matrix: implemented/provider unavailable/unsupported Apple-only/planned.
- [ ] DOC-003 Document macOS Ventura Figure C as reference catalog and Linux-native equivalents.
- [ ] DOC-004 Document UTokyo Wi-Fi Step 1 reference and the corresponding HyprDesk Wi-Fi flow.
- [ ] DOC-005 Troubleshooting for missing NetworkManager, BlueZ, PipeWire, MPRIS, portal, brightness, battery and notification providers; no auto-install.
- [ ] QA-001 cargo fmt --all -- --check.
- [ ] QA-002 cargo check --workspace --locked; cargo test --workspace --locked.
- [ ] QA-003 cargo clippy --workspace --all-targets --locked -- -D warnings.
- [ ] QA-004 Confirm source, Cargo.lock and produced binary remain GTK-free.
- [ ] QA-005 Test Arch + Hyprland + Noctalia without installing extra packages.
- [ ] QA-006 Test every provider's missing-service, permission-denied and disconnect path.
- [ ] QA-007 Confirm provider work never freezes GPUI and all actions show confirmed result.
- [ ] QA-008 Confirm system theme and opted-in Noctalia palette update HyprDesk live.
- [ ] QA-009 Record CI/runtime evidence before checking acceptance boxes.


## 13. Full Linux System Settings & Administration (expanded scope)

The Control Center is intended to become a unified, real system-settings frontend—not only a macOS-style quick-toggle panel. Every setting must be provider-backed, show its effective source/state, and fail honestly when the host lacks support. Prefer stable D-Bus, compositor IPC and documented system interfaces. Do not assume GNOME, KDE, systemd, NetworkManager, PipeWire or a specific hardware feature is installed; detect each provider at runtime.

### Network and connectivity
- [ ] SYS-NET-001 Ethernet device status, link state, speed when exposed, enable/disable and connection profile selection.
- [ ] SYS-NET-002 Wi-Fi saved profiles, auto-connect, hidden networks, forget/edit profile, security types and secure credential handoff.
- [ ] SYS-NET-003 Hotspot create/stop/configure where adapter and backend support AP mode; report unsupported hardware/driver.
- [ ] SYS-NET-004 VPN profile list, connect/disconnect and status; profile editing only for detected supported plugin/backend.
- [ ] SYS-NET-005 Proxy modes (none/manual/auto/PAC) through supported desktop/system settings provider; show effective config and scope.
- [ ] SYS-NET-006 DNS, IPv4/IPv6, routes and MAC settings through a supported connection editor; validate inputs and require appropriate privilege.
- [ ] SYS-NET-007 Airplane mode/radio blocking only where platform exposes a real unified mechanism; distinguish Wi-Fi/Bluetooth toggles from true airplane mode.
- [ ] SYS-NET-008 Mobile broadband/modem/SIM status and connection only when ModemManager or equivalent provider exists.
- [ ] SYS-NET-009 Network diagnostics: interface/address/route/DNS status, latency/connectivity checks, exportable sanitized report; no secret exposure.

### Devices and peripherals
- [ ] SYS-DEV-001 USB device inventory with safe descriptive metadata; no automatic mounting or privileged action without explicit user consent.
- [ ] SYS-DEV-002 Storage devices: discover mounted volumes and available safe mount/eject operations via supported UDisks/provider; never force unmount silently.
- [ ] SYS-DEV-003 Printer/scanner discovery and queue/status/manage actions only through detected CUPS/IPP/provider.
- [ ] SYS-DEV-004 Webcam/microphone device inventory and privacy status only through supported PipeWire/portal/device APIs.
- [ ] SYS-DEV-005 Gamepad, tablet, stylus and specialty peripheral settings only where a real Linux provider exists.
- [ ] SYS-DEV-006 Device detail includes provider, capability, state and a safe “open native settings” fallback.

### Input, locale and user experience
- [ ] SYS-IN-001 Keyboard layout/input source list, add/remove/switch and per-session behavior through supported XKB/Hyprland/input-method APIs.
- [ ] SYS-IN-002 Keyboard repeat, delay, compose key and supported accessibility options; clearly scope session vs system-wide.
- [ ] SYS-IN-003 Mouse, touchpad, tablet and pointer options through Hyprland/libinput or a documented provider; read back effective state after changes.
- [ ] SYS-IN-004 Language, locale, date/time format, region and input-method configuration; distinguish user-session configuration from system locale.
- [ ] SYS-IN-005 Time zone and clock sync status; changing system time or NTP policy must use an authorized system service and explicit privilege flow.
- [ ] SYS-IN-006 Font scaling, cursor theme/size, text scaling and UI accessibility preferences where supported; avoid claiming changes affect apps that do not consume the setting.
- [ ] SYS-IN-007 Default applications, URL/file handlers and MIME associations through supported desktop standards; validate target desktop files.

### Desktop, compositor and session
- [ ] SYS-DESK-001 Hyprland monitor/workspace/window settings through verified IPC/config schema; read current config and avoid unsafe blind rewrites.
- [ ] SYS-DESK-002 Hyprland animation, gaps, borders, decoration, blur and layout settings as optional Hyprland-specific controls; version-detect and expose only supported options.
- [ ] SYS-DESK-003 Session startup/autostart entries with inspect, enable/disable, edit and remove confirmation; validate desktop-entry format and path.
- [ ] SYS-DESK-004 Lock screen, idle timeout, suspend/lock behavior through detected session/idle/power provider; no duplicate competing daemon.
- [ ] SYS-DESK-005 Wallpaper and multi-monitor wallpaper selection with supported Noctalia/desktop/compositor integration; preserve existing user configuration and offer preview/rollback.
- [ ] SYS-DESK-006 Screen capture, sharing and remote desktop controls only through portal/provider with consent and active-session status.
- [ ] SYS-DESK-007 Session actions: lock, logout, restart, shutdown and suspend; show confirmation and use supported login/session manager APIs.

### Power, hardware and performance
- [ ] SYS-PWR-001 Power profile and policy via detected power-profiles-daemon/TLP/other provider; avoid simultaneous conflicting managers.
- [ ] SYS-PWR-002 CPU governor/frequency/boost and thermal policy only via supported kernel/provider interfaces, privilege checks and safe bounds.
- [ ] SYS-PWR-003 GPU details and performance controls only via detected vendor/provider (AMD/NVIDIA/Intel); no universal fake sliders.
- [ ] SYS-PWR-004 Fan and temperature telemetry/control only through supported hwmon/vendor API; read-only by default and safe-range validation for controls.
- [ ] SYS-PWR-005 Battery thresholds/charge limit only on hardware and kernel interfaces that support them; show unavailable otherwise.
- [ ] SYS-PWR-006 Storage SMART/health and filesystem usage through optional detected tools/provider; no mandatory package install.
- [ ] SYS-PWR-007 System monitor: real CPU/RAM/swap/GPU/VRAM/disk/network/process telemetry with sampling limits, source labels and no fabricated metrics.
- [ ] SYS-PWR-008 Resource/process actions (terminate, nice, signal) require confirmation, ownership/permission checks and clear failure feedback.

### Accounts, security and system administration
- [ ] SYS-SEC-001 Firewall status/rules management through detected firewalld/ufw/nftables provider; do not directly rewrite rulesets or imply support for an unknown manager.
- [ ] SYS-SEC-002 System update status and launch/update action through detected distribution package manager only; never auto-install or auto-update without user consent.
- [ ] SYS-SEC-003 Installed application inventory and removal handoff; package removal must show package/dependency impact and use native privileged transaction.
- [ ] SYS-SEC-004 User/group/account overview with permission-aware actions; system account/password changes delegated to authorized service/native UI.
- [ ] SYS-SEC-005 Services: list status and logs through systemd or alternative detected service manager; start/stop/restart/enable/disable actions need privilege checks, confirmation and clear scope (user/system).
- [ ] SYS-SEC-006 Logs/journal viewer with filters, time range and export; redact credentials/tokens and avoid unrestricted sensitive log access.
- [ ] SYS-SEC-007 Security/privacy overview: screen sharing, microphone/camera, network exposure, firewall and update state only when backed by real providers.
- [ ] SYS-SEC-008 Admin actions use polkit or an equivalent supported authorization mechanism; never embed root, sudo password, privileged helper with broad access, or implicit privilege escalation in HyprDesk.

### Backup, recovery and maintenance
- [ ] SYS-MAINT-001 Detect backup applications/configurations and display last-run/status only when an actual provider can report it.
- [ ] SYS-MAINT-002 HyprDesk settings export/import with schema version, validation, preview, conflict handling and rollback.
- [ ] SYS-MAINT-003 System restore/snapshot integration only for detected Timeshift/Btrfs/Snapper or equivalent; clearly label scope and never call it Apple Time Machine.
- [ ] SYS-MAINT-004 Cleanup/storage recommendations must be explain-only by default; deletion requires explicit selection and confirmation.
- [ ] SYS-MAINT-005 Troubleshooting bundle collects only user-approved diagnostics, sanitizes personal/network secrets and previews contents before export.

### Provider architecture, privilege boundaries and UX
- [ ] SYS-ARCH-001 Create a common provider capability/state/action contract with provider identity, availability, permission status, errors and async operation lifecycle.
- [ ] SYS-ARCH-002 Separate read-only status from mutation actions; each mutation reports pending/success/failure and refreshes from authoritative backend state.
- [ ] SYS-ARCH-003 Add provider discovery, capability matrix and version/feature detection; no hardcoded assumption that a utility or daemon is installed.
- [ ] SYS-ARCH-004 Use least-privilege D-Bus/IPC/portal interfaces; privileged operations go through polkit or narrowly scoped helper with audited actions.
- [ ] SYS-ARCH-005 UI labels clearly distinguish user-session, desktop-shell, per-device and system-wide settings.
- [ ] SYS-ARCH-006 Provide search across settings, category navigation, breadcrumbs/back, unsaved-change warnings, reset/restore defaults and contextual help.
- [ ] SYS-ARCH-007 Every setting has read-back/verification, validation, error and unavailable states; no toggle changes its appearance before backend confirmation except an explicitly reversible optimistic state.
- [ ] SYS-ARCH-008 Add provider mock tests for UI/unit tests, but mocks must be test-only and never appear as production fallback/demo data.
- [ ] SYS-ARCH-009 Maintain an implementation matrix for each setting: provider/API, read support, write support, privilege, session/system scope, tests and fallback.
- [ ] SYS-ARCH-010 Full system-control release gate: no setting marked “implemented” until read/write behavior, authorization, error paths and target Arch + Hyprland + Noctalia verification are recorded.


## 14. Implemented core foundations (code exists; UI and runtime acceptance remain open)
- [x] SYS-MON-CORE-001 Read actual RAM, MemAvailable and Swap counters from procfs; bounded values and saturating used-memory arithmetic.
- [x] SYS-MON-CORE-002 Read aggregate CPU tick counters from procfs.
- [x] SYS-MON-CORE-003 Compute CPU utilization between samples; return None for unchanged, invalid or regressing counters.
- [x] SYS-MON-CORE-004 Read system uptime from procfs and reject invalid/negative values.
- [x] SYS-PWR-CORE-001 Detect battery/UPS entries in sysfs and read capacity/status/energy attributes when exposed; no-battery desktop returns an empty list.
- [x] SYS-PROVIDER-CORE-001 Detect optional common CLI providers (NetworkManager, BlueZ, PipeWire/PulseAudio, MPRIS, UPower, systemd, brightness control) and D-Bus socket presence without requiring installation.
- [x] SYS-MON-CORE-005 Connect telemetry to a one-second background worker and initial GPUI Activity Center cards; show explicit live/error status and keep procfs reads off the UI thread.
- [x] SYS-MON-CORE-006 Add bounded procfs process inventory sorted by resident memory, with PID/name/state/UID/RSS metadata; command-line and environment data are deliberately excluded.
- [x] SYS-MON-UI-002 Show top 8 resident-memory processes in Activity Center using a five-second background sample cadence.
- [ ] SYS-MON-UI-001 Add sortable GPUI process table and safe terminate/nice actions with ownership/permission checks.
- [ ] SYS-PROVIDER-CORE-002 Replace binary-presence hints with authoritative D-Bus/service capability queries and per-feature read/write support matrix.
- [x] SYS-PROVIDER-CORE-003 Implement actual NetworkManager Wi-Fi radio/scan and device-status queries, escaped SSID parsing, and honest missing/failure errors (read-only; connect/disconnect and secure credential mutation remain open).
- [x] SYS-PROVIDER-UI-001 Connect Control Center Wi-Fi to real asynchronous refresh and radio enable/disable actions; display actual radio state, visible SSIDs, signal/security, read-back verification and provider errors. Network profile connection/credential entry is still open.
- [x] SYS-PROVIDER-CORE-006 Query real NetworkManager device status for Ethernet/Wi-Fi interface type, connection state and active profile.
- [ ] SYS-PROVIDER-CORE-004 Add real BlueZ, PipeWire, MPRIS and power provider actions, one provider at a time with tests.
- [ ] SYS-PROVIDER-CORE-005 Add provider contract integration tests and Arch + Hyprland + Noctalia runtime verification.


- [x] SYS-PROVIDER-CORE-007 Implement real BlueZ adapter powered/discovering state and paired-device listing via bluetoothctl, with honest provider/command errors.
- [x] SYS-PROVIDER-CORE-008 Add Bluetooth power on/off actions through BlueZ and verify the resulting adapter state.
- [x] SYS-PROVIDER-UI-003 Connect Control Center Bluetooth to asynchronous status refresh and power on/off actions; show paired-device metadata and provider feedback.


- [x] SYS-PROVIDER-CORE-009 Read PipeWire default sink volume/mute via wpctl and expose bounded volume set/mute actions with read-back verification.
- [x] SYS-PROVIDER-UI-004 Connect Control Center to asynchronous PipeWire default-output volume step and mute/unmute actions; show actual read-back state and provider errors.


- [x] SYS-PROVIDER-CORE-010 Read active MPRIS player/status/metadata through playerctl and expose play-pause/next/previous transport actions.
- [x] SYS-PROVIDER-UI-005 Connect Control Center Now Playing to asynchronous metadata refresh and MPRIS transport controls with honest unsupported/no-player errors.


- [x] SYS-DESK-CORE-001 Add narrowly allowlisted Hyprland runtime bool controls (animations, blur, shadow, VFR) through argv-safe hyprctl keyword and read-back; explicitly session-only and no blind config rewrite.
- [x] SYS-DESK-UI-001 Add Settings UI controls for animations, blur and shadow with asynchronous result/error feedback.


- [x] SYS-DISPLAY-CORE-001 Read/set default Linux backlight brightness through optional brightnessctl, validate 0–100%, and verify read-back; unsupported/permission failures remain explicit.
- [x] SYS-DISPLAY-UI-001 Add Control Center 50%/75% backlight presets and refresh, clearly scoped to brightnessctl's detected default backlight (not arbitrary external monitor DDC).


- [x] SYS-PROVIDER-TEST-001 Add host-independent validation tests for PipeWire volume bounds, brightness percentages and malformed NetworkManager saved profile identifiers; no provider invocation occurs for rejected input.


- [x] SYS-APPEAR-CORE-001 Query Noctalia resolved theme mode and palette through documented `noctalia msg theme-mode-get` / `color-scheme-get` IPC; do not scrape or rewrite shell config.
- [x] SYS-APPEAR-CORE-002 Add explicit Noctalia mode set through documented IPC with read-back verification and optional CLI detection.
- [x] SYS-APPEAR-UI-001 Settings page reads active Noctalia mode/palette and offers explicit dark/light sync; HyprDesk theme follows verified resolved mode.
- [ ] SYS-APPEAR-UI-002 Import validated Noctalia palette JSON roles into GPUI semantic theme tokens and live refresh on shell palette changes; precedence and fallback tests required.


- [x] SYS-IN-CORE-001 Read system timezone and NTP/synchronization status via optional timedatectl.
- [x] SYS-IN-CORE-002 Enable/disable NTP through timedatectl's existing system authorization and verify status.
- [x] SYS-IN-UI-001 Settings page shows actual timezone/NTP state and provides explicit NTP on/off/refresh actions.


- [x] SYS-NOTIF-CORE-001 Read Noctalia notification DND status and set on/off through documented IPC with read-back.
- [x] SYS-NOTIF-UI-001 Connect Control Center Focus/DND to real asynchronous status and enable/disable actions with honest provider errors.
