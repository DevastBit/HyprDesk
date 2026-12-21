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

## 3. Bluetooth

Implemented: BlueZ adapter power/status and paired-device inventory, discovery on/off, connect/disconnect for first paired device. Remaining items include a proper device picker, connected-state tracking, forget/pair workflow, and runtime integration tests.

- [x] BT-001 Detect BlueZ adapter and power; per-device connection state is read from `bluetoothctl info` and only explicit `Connected: yes` is shown as connected. Power changes are read back and verified.
- [x] BT-002 Real Bluetooth radio toggle and paired-device list via BlueZ; connected state is shown per device from BlueZ info and is not inferred from pairing.
- [x] BT-003 Each paired-device row has validated argv-safe connect/disconnect actions; connection state is read back after the operation. Forget is implemented per row with explicit second-click confirmation and verified inventory read-back.
- [ ] BT-004 Pairing only through a supported secure agent/backend; otherwise open system settings.
- [ ] BT-005 No adapter/service, permission, pairing and disconnected states.
- [ ] BT-006 Provider parsing tests and target runtime test. Unit coverage now includes MAC validation and strict connected-state parsing; target Arch/BlueZ runtime test remains required.


### Bluetooth incremental acceptance ledger (implementation evidence)
- [x] BT-LEDGER-01 Parse adapter power only from BlueZ's explicit yes/no property.
- [x] BT-LEDGER-02 Parse discovery only from explicit BlueZ property; unknown remains unknown.
- [x] BT-LEDGER-03 List all paired devices instead of selecting only the first.
- [x] BT-LEDGER-04 List known/discovered devices separately from paired inventory.
- [x] BT-LEDGER-05 Validate device address as six hexadecimal octets before any device command.
- [x] BT-LEDGER-06 Reject shell metacharacter injection in address validation.
- [x] BT-LEDGER-07 Pass device address as one argv item; no shell interpolation.
- [x] BT-LEDGER-08 Read per-device connection state through BlueZ info output.
- [x] BT-LEDGER-09 Treat missing/unknown Connected property as disconnected, not as a false positive connected state.
- [x] BT-LEDGER-10 Add positive Connected: yes parser test.
- [x] BT-LEDGER-11 Add negative Connected: no parser test.
- [x] BT-LEDGER-12 Add missing/unexpected-property parser test.
- [x] BT-LEDGER-13 Add case-sensitivity guard test for BlueZ property parsing.
- [x] BT-LEDGER-14 Verify connect operation by reading back Connected state.
- [x] BT-LEDGER-15 Verify disconnect operation by reading back Connected state.
- [x] BT-LEDGER-16 Verify Bluetooth power toggle by reading back adapter power.
- [x] BT-LEDGER-17 Show connection state in each paired-device row.
- [x] BT-LEDGER-18 Disable Connect action while device is already connected.
- [x] BT-LEDGER-19 Disable Disconnect action while device is not confirmed connected.
- [x] BT-LEDGER-20 Require second-click confirmation before forgetting a paired device.
- [x] BT-LEDGER-21 Verify paired-device inventory after Forget and report mismatch as failure.
- [ ] BT-LEDGER-22 Test real BlueZ behavior on target Arch host (not available from remote code editing).
- [ ] BT-LEDGER-23 CI green for this commit and target runtime behavior recorded.
- [ ] BT-LEDGER-24 Pairing/PIN/passkey secure agent workflow; not implemented yet.
- [ ] BT-LEDGER-25 Provider command timeout/cancellation and robust daemon disappearance handling; still open.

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
- [x] SOUND-002 Show actual output/input devices and defaults from wpctl inventory; both sink and source rows are shown, with default markers.
- [ ] SOUND-003 Working volume slider, mute, output/input selection and backend-confirmed state.
- [ ] SOUND-004 Input controls/levels only when real data is exposed.
- [ ] SOUND-005 MPRIS discovery and real Now Playing title/artist/album/artwork/status.
- [ ] SOUND-006 Play/pause/next/previous/seek only when player advertises capability.
- [ ] SOUND-007 Handle no service/player, multiple players, missing metadata, device removal and failed commands.
- [ ] SOUND-008 Provider/parser/capability tests and target integration tests.


### Sound incremental acceptance ledger (implementation evidence)
- [x] SOUND-LEDGER-01 Parse wpctl default sink volume from provider output.
- [x] SOUND-LEDGER-02 Reject missing volume values rather than display fabricated 0%.
- [x] SOUND-LEDGER-03 Reject NaN volume read-back.
- [x] SOUND-LEDGER-04 Reject infinite volume read-back.
- [x] SOUND-LEDGER-05 Reject negative volume read-back.
- [x] SOUND-LEDGER-06 Reject implausible volume read-back above parser ceiling.
- [x] SOUND-LEDGER-07 Read explicit MUTED token as true.
- [x] SOUND-LEDGER-08 Read absence of MUTED token as unmuted.
- [x] SOUND-LEDGER-09 Avoid false mute from unrelated NOT_MUTED text.
- [x] SOUND-LEDGER-10 Parse sinks and sources as distinct device types.
- [x] SOUND-LEDGER-11 Preserve provider's explicit default marker.
- [x] SOUND-LEDGER-12 Ignore malformed non-numeric device IDs.
- [x] SOUND-LEDGER-13 Ignore empty device-name rows.
- [x] SOUND-LEDGER-14 Preserve numeric IDs and full descriptive names in inventory.
- [x] SOUND-LEDGER-15 Validate sink selection against fresh real sink inventory before issuing wpctl.
- [x] SOUND-LEDGER-16 Validate source selection against fresh real source inventory before issuing wpctl.
- [x] SOUND-LEDGER-17 Reject zero and excessive IDs before provider commands.
- [x] SOUND-LEDGER-18 Keep source/sink selection argv-based; no shell interpolation.
- [x] SOUND-LEDGER-19 Add visible per-device “Use input” controls for real PipeWire sources.
- [x] SOUND-LEDGER-20 Read back device inventory after source selection and show provider-confirmed result/error.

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

---

# AUTHORITATIVE FEATURE CONTRACT — macOS Ventura Control Center parity on Linux

> **Source of truth:** This document alone defines Control Center scope, required behavior, settings, implementation status and acceptance criteria for HyprDesk. Before every task, read this file and select exact IDs below. Other task lists, roadmap notes, screenshots, UI mockups or chat messages must not override this contract. A menu title, static card, mock value, visual toggle without backend action, or successful compilation is not completion. Keep this document updated in the same commit as feature work; record evidence before changing any acceptance checkbox.

## Product definition and shared behavior

Every module must be a complete interactive feature, not a decorative tile:

- Compact Control Center card with icon, title, meaningful live summary, state and primary quick action.
- Click/keyboard activation of quick switch performs the real operation; clicking title/disclosure opens dedicated expanded details.
- Expanded view includes title, back/close, live state, full supported controls, current selection, refresh/event update, provider details and native-settings handoff where needed.
- Explicit states: idle, loading, pending, active, inactive, unavailable, unsupported, permission-required, failed and stale. Never show success before provider confirmation. Revert optimistic state on failure.
- Every operation uses a real detected provider, validates inputs, runs off UI thread, has timeout/cancellation, returns structured result and reads authoritative state back.
- Provider/API, device, user-session vs system scope, read/write capability and authorization requirement are discoverable.
- Empty/missing/disconnected/unsupported/error states explain reason and recovery. No demo networks, fake devices, guessed percentages, fabricated battery time, fake signal bars or sample media in production.
- Provider events update state; bounded polling only as fallback. No continuous expensive scan.
- Mouse, keyboard and accessibility labels work; visible focus/hover/pressed/disabled/error states; fractional scaling and resize without clipping.
- Destructive/security-sensitive actions require confirmation. Secrets never appear in logs, config, crash reports or telemetry.
- Tests cover parsing, validation, state transitions, success, absent provider, permission denial, timeout, disconnect and read-back mismatch.

## Control Center layout, catalog and editing

- [ ] UI-CC-101 Match Ventura hierarchy: compact panel, grouped modules, concise live summaries, recognizable iconography, consistent spacing, hover/pressed feedback and disclosure.
- [ ] UI-CC-102 Switch toggles real feature; title/arrow opens detail; slider changes real backend value with debounce and read-back.
- [ ] UI-CC-103 Scrollable on short screens; no clipped card/footer; keyboard traversal; sensible min/max dimensions.
- [ ] UI-CC-104 Open/close via real Hyprland keybind/window action and/or Noctalia integration; no orphan duplicate tray panel.
- [ ] UI-CC-105 Escape/outside close where appropriate; restore invoking focus; avoid inappropriate focus stealing.
- [ ] UI-CC-106 Visibility, pinning, ordering and size persist in versioned user config; validate IDs and recover corrupt config.
- [ ] UI-CC-107 Catalog editor: search, categories, availability filter, add/remove, reorder, pin/unpin, supported sizes, preview, Apply/Cancel/Reset.
- [ ] UI-CC-108 Drag-drop has keyboard alternatives and accessible reorder announcements.
- [ ] UI-CC-109 Default layout is reference-driven; user customization does not overwrite defaults or Noctalia panel.
- [ ] UI-CC-110 Test light/dark, fractional scale, narrow/short dimensions, keyboard-only and missing-provider states.

## Module contracts — card, detail settings, operations and acceptance

### M-WIFI — Wi-Fi
Card: actual radio state, connection state, SSID and signal (provider-supplied only); quick radio toggle and detail disclosure.
Detail: adapter selector for multiple radios; adapter/driver; Wi-Fi master switch and read-back; current connection SSID/interface/signal/frequency/band/channel/security/IP/profile; available BSS list with SSID/signal/security/band/saved marker; sorting; refresh/scan progress/debounce/cancel; connect/disconnect/reconnect; saved profile list; auto-connect; rename/edit/forget; hidden-network SSID/security flow; secure WPA personal/enterprise credential handoff; IPv4/IPv6 automatic/manual, DNS, routes, proxy, MTU and MAC options only when NM exposes safe support; native Network Settings link.
States: no adapter, radio off, rfkill blocked, scanning, no networks, connecting, auth error, DHCP failure, connected/disconnected, profile unavailable, NM absent.
Secrets must use NM/system secret agent; never store/log/show plaintext. D-Bus preferred; argv-safe nmcli fallback only.
- [ ] WIFI-101 Multiple adapters and rfkill distinction.
- [ ] WIFI-102 Scan lifecycle, BSS metadata, profiles and refresh.
- [ ] WIFI-103 Secure connect, profile connect/disconnect and secret-safe handling.
- [ ] WIFI-104 Forget, auto-connect, editing or native handoff.
- [ ] WIFI-105 Tests: duplicate SSID, hidden network, no adapter, rfkill, no NM and auth failures.

### M-BLUETOOTH — Bluetooth
Card: power, paired/connected count, connected device summary, real power toggle.
Detail: adapter selector/name/address/power/discoverability/discovery; paired, connected and nearby lists separated; name/address/device class/trusted/paired/connected state and battery only when exposed; start/stop bounded discovery; secure pair agent/passkey flow; per-device connect/disconnect; trust/untrust/forget confirmation; audio device route to Sound; errors for absent adapter/daemon, permissions, timeout, rejected pair, vanished device and unsupported profile.
- [ ] BT-101 Per-device chooser/state/action, not first-device-only.
- [ ] BT-102 Secure pair/trust/agent flow; forget is implemented per device with BlueZ remove and verified paired-list read-back, but still needs explicit confirmation UI and runtime integration test.
- [ ] BT-103 Handle hot unplug/disconnect during action.
- [ ] BT-104 Test no adapter/BlueZ, discovery timeout and paired-but-disconnected.

### M-SHARE — Nearby sharing (AirDrop-inspired, not AirDrop)
Card/detail: actual provider status, peer list, receive availability and incoming-transfer status; peer identity/trust/provider; send file(s) to peer with name/size/consent/progress/cancel/result; receive consent with sender/file/size/destination/reject/accept/progress; visibility/trust/destination/notification settings; auto-accept off by default; threat model/firewall/network/privacy explanation. Never claim AirDrop interoperability unless real.
- [ ] SHARE-101 Select and document maintained Linux provider/protocol.
- [ ] SHARE-102 Review peer auth, consent, traversal, symlinks, overwrite, malicious filenames, size limits and exposure.
- [ ] SHARE-103 End-to-end real transfer tests; disable until secure provider is available.

### M-FOCUS — Focus / Do Not Disturb
Card: actual DND state/profile, real one-click toggle and expiry if provider exposes it.
Detail: DND read/write/read-back; Quiet/Work/Study/Gaming/Personal profiles labeled HyprDesk policy unless daemon supports named modes; duration/expiry/schedule only if reliably enforced; allowed apps/urgent notifications, banner/sound suppression and exceptions only if daemon supports; profile rules/automatic triggers; native notification settings.
- [ ] FOCUS-101 Detect real notification daemon/API, not Noctalia presence alone.
- [ ] FOCUS-102 Toggle/profile changes read back.
- [ ] FOCUS-103 Timer survives/reconciles restart or explicitly session-only.
- [ ] FOCUS-104 Test missing daemon, external changes and expiration.

### M-WORKSPACE — Stage Manager-inspired workspace focus
Card: current workspace and real focus/layout status; never label as Apple's Stage Manager.
Detail: workspace list/current/monitor mapping/window inventory; create/rename/switch/move/focus where supported; real validated presets for single-task, coding, research, media, presentation and multi-window; configure group/focus/gaps/layout only when supported; preview affected windows, Apply/Cancel, backup/restore; no blind config rewrite.
- [ ] STAGE-101 Safe Hyprland IPC window/workspace operations with read-back.
- [ ] STAGE-102 Presets are defined, previewable, reversible and versioned.
- [ ] STAGE-103 Handle monitor removal, window destruction and config conflict.

### M-MIRROR — Screen Mirroring / Casting
Card: actual display/mirroring state and target; never claim AirPlay absent provider.
Detail: local monitors separated from wireless targets; local Mirror/Extend, arrangement/mode/scale where supported; wireless target discovery, protocol/capability, connect/disconnect, status and reported quality/latency; protected content/audio limits; no target, unsupported protocol, permission/auth/failure/disconnect states.
- [ ] MIRROR-101 Choose maintained real Linux casting backend before claiming support.
- [ ] MIRROR-102 Local multi-monitor vs wireless casting separated.
- [ ] MIRROR-103 Real connection tests; unsupported AirPlay shown honestly.

### M-DISPLAY — Display
Card: active display summary, actual brightness slider/preset and Night Light toggle only if supported.
Detail: monitor picker; identity/connector/active/preferred and current mode/resolution/refresh/scale/position/rotation/HDR/VRR only when exposed; brightness 0–100 safely mapped to hardware range, read-back, per-device, debounce, reset, permission and unsupported states; distinguish internal backlight from external DDC; Night Light on/off/temperature/schedule only with provider; color profile only through color management; resolution/refresh/scale/position/rotation valid modes with timed preview, confirm/revert; mirror/extend and arrangement; native settings. True Tone explicitly Apple-only.
- [ ] DISPLAY-101 Per-monitor controls via Hyprland/DRM/provider.
- [ ] DISPLAY-102 Safe preview and timed rollback for display mode.
- [ ] DISPLAY-103 Brightness discovery/bounds/no-permission/external monitor tests.
- [ ] DISPLAY-104 Night Light/color provider-backed; no fake True Tone.

### M-SOUND — Sound
Card: master volume/mute, default output name and live slider.
Detail: output volume/mute/step/read-back; output and input picker with type/profile/availability/default/channel data; mic level/mute/privacy only when exposed; per-app playback/capture streams and volume/mute if API supports; audio profile (analog/HDMI/Bluetooth A2DP/HFP) only valid provider profiles; balance/channel/test sound when supported; backend, hotplug, no sink/source, suspended stream and permission errors; native settings.
- [ ] SOUND-101 Real outputs/inputs, per-device selection, master volume/mute.
- [ ] SOUND-102 Per-stream controls and verified read-back.
- [ ] SOUND-103 Profile/BT routing and hotplug without stale data.
- [ ] SOUND-104 Tests: PipeWire absent, PulseAudio compat, no devices, hotplug and bounds.

### M-NOWPLAYING — Now Playing
Card: real active player/title/artist/artwork/state and capability-based controls; genuine no-player state.
Detail: multiple MPRIS player chooser; app identity; title/artist/album/artwork/duration/position; play-pause/previous/next/seek/rate only if capability advertised; smooth bounded progress updates, seek on release; stopped/playing/paused/no-player/player-gone/unsupported states; bounded safe artwork cache.
- [ ] MEDIA-101 Multi-player chooser and capability-based transport.
- [ ] MEDIA-102 Metadata/artwork/progress verified with real MPRIS apps.
- [ ] MEDIA-103 Handle player start/exit and unsupported actions.

### M-ACCESSIBILITY — Accessibility Shortcuts
Card: supported configured shortcuts/current assistive state only.
Detail: discover zoom/magnifier, screen reader, contrast, color filters, cursor size, on-screen keyboard, sticky/slow keys and visual/audio aids only if provider exists; support/current value/action/scope/source; shortcut select/key combo with conflict validation; add/remove/test/open native settings; Linux equivalents named honestly.
- [ ] ACCESS-101 Provider detection and real actions.
- [ ] ACCESS-102 Shortcut editor, conflict detection, keyboard and persistence.
- [ ] ACCESS-103 Missing service and settings handoff tests.

### M-BATTERY — Battery
Card: real percentage, charge state, power source and warnings; desktop without battery = Not applicable.
Detail: battery/UPS selector; percentage, charging state, energy/capacity, voltage/current, health/design capacity, cycles, rate/time only if exposed; charging/discharging/full/plugged/critical/degraded/unknown/absent; power profile through detected provider without conflicting managers; battery display, power saving, dim/idle/suspend only real API; charge thresholds only supported hardware; app energy only real source; native settings.
- [ ] BAT-101 UPower inventory/state transitions.
- [ ] BAT-102 Profiles/limits provider-backed and permission-checked.
- [ ] BAT-103 Desktop/no battery/multiple battery/no estimate/unsupported limit tests.

### M-HEARING — Hearing / audio accessibility
Card: supported hearing/audio feature and device from actual source.
Detail: compatible hearing devices only if provider exposes capability; mono/balance, visual sound alerts, captions or assistive audio only if Linux service supports; route/volume links to Sound; provider and limitations.
- [ ] HEAR-101 Define Linux equivalent and provider before control UI.
- [ ] HEAR-102 Do not claim Apple feature/protocol compatibility.

### M-USER — Fast User Switching
Card: current user/session and lock/switch availability.
Detail: authorized AccountsService user list and session state, no sensitive account info; switch/lock/logout with confirmation and native login-manager handoff; active sessions/display/session type; no password UI or sudo/root switching.
- [ ] USER-101 Detect display manager/logind/AccountsService and authorized scope.
- [ ] USER-102 Real switch/lock/logout tested.
- [ ] USER-103 Single session/no display manager/permission failure.

### M-KEYBOARDLIGHT — Keyboard Brightness
Card: real keyboard backlight value and slider/toggle only when device exists.
Detail: keyboard backlight device list/current/max/source; slider mapped to actual range; 0/25/50/75/100 presets; auto-off only if device/provider supports; multiple device selection, refresh, permissions and absent state; never confuse display brightness with keyboard backlight.
- [ ] KBL-101 Detect keyboard backlight independently from screen.
- [ ] KBL-102 Read/write/read-back, bounds and permissions.
- [ ] KBL-103 Multiple/no-device tests.

## Menu Bar Only integrations

### MB-CLOCK — Clock
Time/date/calendar/time zone from real local provider; 12/24h, date format, seconds, weekday/date/calendar visibility; multiple clocks only if configured; calendar events only via real connected provider and privacy disclosure. Avoid duplicate Noctalia clock by default.
- [ ] CLOCK-101 Persist settings and respect locale/time zone.

### MB-SPOTLIGHT — Search / Launcher
Linux-native provider, not Apple Spotlight; app/file/settings and optional web search; categories, keyboard navigation, ranking, recent search opt-in, clear history, index scope/exclusions/privacy; launch/open file/settings/safe actions; source and no-result/error states; exclude sensitive paths by default.
- [ ] SEARCH-101 Provider, indexing/privacy and search actions tested.

### MB-VOICE — Voice Assistant
Siri is Apple-only. “Voice Assistant” only when real local/cloud provider configured; enable, mic selection, wake-word support, push-to-talk shortcut, language and permission/privacy only if provider supports. No fake listening animation or always-on mic.
- [ ] VOICE-101 Detect provider, explain mic permission and unsupported state.

### MB-BACKUP — Backup / Time Machine equivalent
Name actual Linux provider, never call it Apple Time Machine; target, last success, next run, progress, error and retention only if reported; run/pause/resume/restore only documented safe API; restore destination/overwrite preview and confirmation; distinguish data backup, snapshot and HyprDesk export.
- [ ] BACKUP-101 Provider discovery and truthful read-only status.
- [ ] BACKUP-102 Run/restore API and confirmation tested.

### MB-VPN — VPN
Card actual connection/profile/provider; detail profile list, state, connect/disconnect, error, auto-connect; edit server/protocol/routes/DNS/split tunnel/credentials only supported NM plugin/native editor; secret-agent handling; no provider = unavailable, never infer from generic process/interface.
- [ ] VPN-101 Profile enumeration, connect/disconnect and read-back.
- [ ] VPN-102 Secure edit/credential and failure tests.

## Expanded Linux System Settings pages

### SYS-NETWORK
Ethernet status/link/speed/profile; Wi-Fi scan/saved/hidden/connect/forget/auto-connect/edit; VPN/proxy state and manual/auto/PAC only real provider; IPv4/IPv6, address/prefix/gateway/DNS/routes/MTU/MAC with validation/rollback; hotspot/modem/airplane mode only supported; diagnostics for interface/address/route/DNS/gateway/connectivity and sanitized export.
- [ ] SYS-NET-UI-101 Every setting has provider mapping, read-back, scope and privilege label.

### SYS-DEVICES
USB/peripheral inventory; storage mounted-volume/usage/mount/eject via UDisks or equivalent with safe unmount and confirmation; printer/scanner queue/status via CUPS/IPP; webcam/mic and privacy only supported API; gamepad/tablet/stylus only real provider; safe action scope and source.
- [ ] SYS-DEV-UI-101 Hotplug and absent-provider tests; no unsafe auto mount/eject.

### SYS-INPUT-LOCALE
Keyboard layout/source add/remove/select and session/global scope; repeat/delay/compose/accessibility and shortcut conflict; mouse/touchpad speed/acceleration/scroll/tap/gestures/handedness only Hyprland/libinput/provider; language/locale/region/date/time format/time zone/NTP/input method; font scaling/cursor theme-size/default apps/MIME via desktop standards.
- [ ] SYS-INPUT-UI-101 Validate and read back; clearly label session vs global.

### SYS-DESKTOP-HYPRLAND
Monitor/workspace/window controls through verified IPC and installed version; animations/gaps/borders/decoration/blur/shadow/layout/input only supported; keybind/window rule editor parses config, shows source, validates syntax/conflicts, previews, backs up, atomically writes, reloads, reads back and rolls back; autostart inspect/edit/remove with desktop-entry validation; wallpaper via detected Noctalia/provider preview/restore; lock/idle/suspend via existing provider; lock/logout/suspend/restart/shutdown with confirmation and session APIs.
- [ ] SYS-DESK-UI-101 Config editor parse errors/line references/conflicts/reversible apply.

### SYS-POWER-HARDWARE
Power profiles/CPU governor/frequency/boost/GPU options only detected providers; GPU vendor/sensors edge/hotspot/memory junction/fan/VRAM/usage only when each sensor exists with units/source; fan control read-only default, write requires documented safe bounds/privilege/thermal warning; battery thresholds only supported; SMART/storage health optional; system monitor CPU/RAM/swap/GPU/VRAM/disk/network/process with bounded sampling, sort/filter, ownership and safe terminate/nice.
- [ ] SYS-HW-UI-101 No universal fake sliders; all capability-driven and verified.

### SYS-SECURITY-ADMIN
Firewall via detected manager, never rewrite unknown rules; updates/packages via native package manager with transaction impact and explicit confirmation; Accounts/groups via authorized service; service status/log/start/stop/restart/enable/disable with scope/privilege; journal filters/time/category/redaction; privacy status only real provider; polkit/equivalent authorization; no embedded root helper/password or silent privilege escalation.
- [ ] SYS-ADMIN-UI-101 Authorization, transaction, scope and sanitized log tests.

### SYS-BACKUP-MAINTENANCE
Detect backup/snapshot provider and scope; HyprDesk export/import with schema, preview, validation, conflict and rollback; system restore only real Timeshift/Btrfs/Snapper etc.; cleanup read-only until explicit file selection and confirmation; diagnostic bundle preview, secret sanitization and approval.
- [ ] SYS-MAINT-UI-101 Backup/restore/diagnostics tested against real provider and safe failure.

## Phase 0 regression audit

- [x] BT action rows use structured BlueZ device records and pass validated MAC addresses directly, never parse names from presentation strings.
- [x] BlueZ discovery/pair/connect/disconnect/forget operations have bounded process execution and read-back checks.
- [x] Symlinked Hyprland config writes preserve the link and atomically replace the resolved target with a backup.
- [x] Config apply verifies IPC and `configerrors` after reload; rollback also verifies restored config and IPC.
- [x] Lua config runtime workspace/focus/close and allowlisted option changes use Lua dispatcher/eval syntax; hyprlang retains its dispatcher path.
- [x] Long-running socket/telemetry loops run on dedicated threads rather than GPUI's shared background executor.
- [x] Shared provider command runner applies timeouts, kills stalled children and drains stdout/stderr concurrently.
- [x] Fix literal backslash-n output in Bluetooth/audio inventories and README project-status formatting.
- [x] Separate NetworkManager scan inventory from device/interface state in the Network Studio.
- [x] Merge duplicate CI workflows; configure fmt check, locked check/test, strict Clippy, release build and no-GTK source/linkage gate.
- [x] Declare Rust 1.100 MSRV from current GPUI Kit locked dependency requirements.
- [x] `cargo fmt --all -- --check` and `cargo check --workspace --locked` pass on current main in CI.
- [ ] CI tests, strict Clippy, release build and no-GTK gate pass for current main (pending run).
- [ ] Target Arch + Hyprland provider/runtime/screenshot acceptance (pending owner verification).

## Definition of done

A task is complete only when:
1. It exists in reference-oriented UI, not just title/placeholder.
2. All specified settings/actions are implemented or explicitly unsupported with honest fallback.
3. Real provider reads state and performs mutation wherever write support is claimed.
4. Operation is read back and UI reflects authoritative state.
5. Loading/pending/error/permission/unavailable/unsupported/disconnected states are handled.
6. Inputs, secrets and privilege boundaries are reviewed.
7. Unit/provider and applicable integration tests pass.
8. CI passes fmt/check/test/clippy with warnings denied and target Arch + Hyprland + Noctalia runtime evidence is recorded.
9. Known limitations and provider mapping are documented here.
10. No other document, screenshot or assistant claim substitutes for these acceptance requirements.

## Reference sources
- Apple Support, Quickly change settings with Control Center: https://support.apple.com/guide/mac-help/quickly-change-settings-with-control-center-mchlc9d0e1f2/mac
- Apple Support UK, Quickly change settings with Control Centre: https://support.apple.com/en-gb/guide/mac-help/mchlc9d0e1f2/27/mac/27
- Apple Support, Use Control Center (interaction, customization and privacy indicators): https://support.apple.com/en-mide/guide/mac-help/mchl50f94f8f/27/mac/27
- Apple Support UK, Customize menu bar: https://support.apple.com/en-gb/guide/mac-help/mchl4af84660/mac
- TechRepublic, Customize macOS Ventura Control Center (user reference, Figure C): https://www.techrepublic.com/article/customize-macos-ventura-control-center/
- Ventura Control Center module reference: https://hcsonline.com/images/PDFs/System_Settings_Ventura.pdf#page=28

Reference note: Apple's current support pages may cover newer releases; confirm taxonomy and behavior against Ventura Figure C when matching the user's original screenshot. macOS names are visual/interaction references only. Linux features must use real Linux provider names and must not imply Apple protocol compatibility. This document is a specification, not proof of implementation; unchecked tasks remain open.


## Control Center UI redesign acceptance ledger (macOS Ventura Figure C reference)

The previous full-width provider cards and developer-facing status copy are not an acceptable Control Center UI. The dashboard must lead with compact, user-facing quick controls; diagnostics belong in module detail/error disclosure.

- [x] UI-CC-001 Replace provider-status-first layout with an interactive quick-control dashboard.
- [x] UI-CC-002 Add compact Wi-Fi tile with live radio/network state and real enable/disable/refresh actions.
- [x] UI-CC-003 Add compact Bluetooth tile with live adapter/device state and real power/discovery/refresh actions.
- [x] UI-CC-004 Add Sound tile with provider-reported volume/mute/devices and actual volume/mute/refresh operations.
- [x] UI-CC-005 Add Focus tile backed by Noctalia DND provider actions and refresh.
- [x] UI-CC-006 Add Display brightness tile using detected brightness provider actions.
- [x] UI-CC-007 Add Now Playing tile using MPRIS metadata and advertised transport actions.
- [x] UI-CC-008 Use theme semantic colors, compact rounded tile surfaces and paired-column layout consistent with GPUI Kit theme.
- [x] UI-CC-009 Remove duplicate saved-profile inventory and the developer-facing “provider-first behavior” explainer from dashboard.
- [ ] UI-CC-010 Verify tile layout at narrow window sizes and supported scaling; prevent overflow and ensure accessible keyboard navigation.
- [ ] UI-CC-011 Verify each tile action on target Arch/Hyprland host and confirm read-back state.
- [ ] UI-CC-012 Add per-tile detail expansion/popup matching macOS Control Center interaction pattern.
- [ ] UI-CC-013 Replace button-step volume adjustments with a real continuous slider when GPUI Kit supports a suitable control.
- [ ] UI-CC-014 Add actual Wi-Fi scan results as selectable rows with secure connect handoff; no profile-order-based connect UX.
- [ ] UI-CC-015 Add Bluetooth discovered-device picker and secure pairing-agent handoff; keep unsupported pairing explicit.
- [ ] UI-CC-016 CI green and visual acceptance screenshot compared against Figure C reference.

Implementation note: dashboard tiles currently reuse existing provider-backed actions and state. Marked UI items describe code presence, not runtime/visual acceptance. Runtime and visual tasks remain open until checked on the user's Arch system.

## Home dashboard reference acceptance ledger

Home must follow `docs/design/HOME_DESIGN_REFERENCE.md` and the owner's 1440×900 dark mockup. Data must be live and missing values must never be replaced by the mockup's sample values.

### Supplied reference image

![HyprDesk Home reference](../design/reference/home-reference.webp)



- [x] HOME-001 Use live procfs CPU and memory metrics in the Home overview.
- [x] HOME-002 Use detected GPU sysfs utilization when available; render unavailable honestly.
- [x] HOME-003 Show actual Hyprland workspace/window inventory and focus actions, without demo windows.
- [x] HOME-004 Provide Home quick navigation to live Wi-Fi, Bluetooth, Focus, Sound, Display and media controls.
- [x] HOME-005 Show live session status and uptime in the Home header.
- [x] HOME-005a Show time-aware greeting and local date from the Linux clock, refreshed once per minute; include real uptime.
- [x] HOME-005b Derive the attention pill from the real pacman update count, with explicit no-update/unavailable states.
- [ ] HOME-005c Add safe power menu, other alert providers and exact pill/button visuals.
- [x] HOME-006 Use the reference's four-card dashboard grouping: System Pulse, Control Center, Workspaces, Needs Attention.
- [x] HOME-007 Show live battery state only from host telemetry; no hard-coded charge or health.
- [x] HOME-007a Render a capacity progress bar from the real battery percentage when reported by sysfs/UPower host telemetry.
- [ ] HOME-007b Derive remaining time and battery health only from a supported provider; hide unsupported fields.
- [x] HOME-008 Commit an embedded, compressed preview of the owner-supplied Home reference image at `docs/design/reference/home-reference.webp`.
- [ ] HOME-008b Replace the 640×400 preview with the original full-resolution image asset while preserving the same repository path.
- [x] HOME-008a Bundle and load GPUI Kit dark/light themes using the reference navy, teal, indigo, amber, sidebar and surface colors.
- [ ] HOME-009 Implement true concentric nested CPU/memory/GPU rings matching the reference geometry and visual comparison.
- [x] HOME-009a Implement individual provider-driven CPU/memory/GPU circular percentage gauges with tracks and progress arcs using native GPUI SVG rendering.
- [x] HOME-009b Read CPU package temperature only from recognized coretemp/k10temp/zenpower hwmon labels; show honest unavailable state otherwise.
- [x] HOME-009c Read root filesystem usage through validated `df -P /` output and use live used percentage/capacity in the Storage gauge.
- [x] HOME-010 Collect bounded real network/GPU history samples and render the reference sparklines; CPU remains a live percentage gauge.
- [x] HOME-010a Collect bounded real GPU utilization samples and render the Graphics history sparkline.
- [x] HOME-010b Read /proc/net/dev counters, calculate RX/TX bytes-per-second from consecutive real samples, retain a bounded 60-sample history and render the live network sparkline.
- [ ] HOME-011 Implement the exact compact Control Center tile visual states, iconography, 2×2 geometry and tile detail expansion.
- [x] HOME-011a Connect Home Wi-Fi and Bluetooth quick tiles to real radio power toggles with read-back status.
- [x] HOME-011b Implement four quick-control tiles in 2×2 rows with active accent and inactive ghost states.
- [ ] HOME-011c Add matching line icons and click-to-expand detail panels.
- [x] HOME-012 Add a continuous volume slider; provider writes occur on release rather than on every drag event, then PipeWire state is read back.
- [x] HOME-013 Add a continuous brightness slider with provider detection, release-only writes and read-back; hide when unsupported.
- [x] HOME-013a Implement the brightness slider with provider state and read-back on release.
- [x] HOME-013b Hide the brightness slider row entirely when no supported backlight provider is detected.
- [ ] HOME-014 Implement MPRIS Now Playing artwork/title/artist and capability-gated play/pause/next/previous actions.
- [x] HOME-014a Show provider-sourced media metadata/status and expose previous/play-pause/next/refresh actions through the existing MPRIS provider.
- [x] HOME-014b Query separate MPRIS title/artist/album/artwork URI fields and render title, artist and album as distinct text lines.
- [ ] HOME-014c Render artwork safely from supported URI types and disable transport actions when the player lacks that capability.
- [ ] HOME-015 Render real workspace mini-layout previews from compositor client geometry and focus workspace on click.
- [x] HOME-015a Show live workspace/window counts, switch actions and compact app-class preview blocks sourced from actual Hyprland clients.
- [ ] HOME-015b Render client geometry as proportional window miniatures and highlight the active workspace/client.
- [ ] HOME-016 Query real update/firewall providers; hide rows when unsupported and derive attention count only from actionable real warnings.
- [ ] HOME-017 Implement responsive 2:1 main column sizing, wrap behavior, keyboard focus, 2px focus ring, reduced-motion and fractional scaling acceptance.
- [x] HOME-017a Set 2:1 card flex-basis and enable wrapping on both Home dashboard rows.
- [ ] HOME-017b Verify narrow widths, keyboard navigation/focus ring, reduced motion and fractional scaling on target GPUI runtime.
- [x] HOME-018 Remove the generic app chrome and suppress the duplicate page title strip on Home.
- [ ] HOME-019 Verify 1440×900 and narrow-window screenshots on Arch + Hyprland + Noctalia against the reference.
- [ ] HOME-020 Record visual diff, provider integration results, CI green and target runtime acceptance.

