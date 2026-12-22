# HyprDesk Home — visual and behavior reference

This document records the owner-provided Home screenshot and its design prompt as the binding visual specification.

## Reference asset

The owner supplied the 2048×1280 dark Home mockup in chat on 2026-12-21. A compressed 640×400 preview is committed at `docs/design/reference/home-reference.webp` and embedded below. The original 2048×1280 asset remains pending; the preview is a reduced copy, not a substitute for full-resolution visual acceptance.

![Owner-provided Home reference](reference/home-reference.webp)

A 1440×900 render of the same design (down-scaled from the 2880×1800 source) is committed at `docs/design/reference/home-reference-1440.webp` for pixel comparison:

![Home reference, 1440×900](reference/home-reference-1440.webp)

The implementation lives in `src/home.rs` (view, sidebar, samplers) and `crates/hyprdesk-core/src/overview.rs` (bounded providers).

## Canvas and layout

- Target screenshot: 1440×900 logical px, dark theme, no fake device frame.
- Sidebar: 240px, deep navy translucent fill, thin divider, compact grouped navigation.
- Main content: remaining width, 24px vertical / 28px horizontal padding, 18px gutters.
- Header row above dashboard cards; content grid uses a 2-column layout with a wider left column (about 2.0× right column).
- Top row: System Pulse on left, Control Center on right.
- Bottom row: Workspaces on left, Needs Attention on right.
- Responsive behavior: wrap into one column below the supported width; no horizontal clipping or squeezed controls.

## Palette

| Token | Value |
|---|---|
| background | `#0A0E17` |
| teal accent | `#5EEAD4` |
| indigo accent | `#A5B4FC` |
| amber accent | `#FBBF24` |
| primary text | `#EEF2FA` |
| navigation text | `#C6CFE0` |
| secondary text | `#B7C1D6` |
| muted text | `#9BA8C0` |
| section label | `#8391AD` |
| workspace surface | `#111A2A` |
| window preview 1 | `#27365C` |
| window preview 2 | `#1F4A49` |
| window preview 3 | `#2A3352` |
| window preview 4 | `#3B2F52` |

## Surfaces

- Hero/System Pulse card: subtle top-to-bottom white overlay (6.5% to 2.5%), 1px white 9% border, 24px radius, soft deep shadow.
- Control Center card: white 4% surface, 9% border, 24px radius, 16px padding.
- Bottom cards: white 3.5% surface, 8% border, 24px radius, 18–20px padding.
- Inset wells: near-black 24–28% surface, 16–18px radius.
- Avoid heavy live blur; favor translucent surfaces for low GPU/RAM overhead.

## Typography

- Space Grotesk headings/numbers, Inter body, if fonts are installed; always provide robust system fallbacks.
- Greeting 30/36, card titles 18/600, ring center 26/700, key percentages 24/600.
- Body 13–14px, navigation 13.5px, captions 12px, section labels 11px uppercase with 0.09em tracking.

## Sidebar

- 36×36 mint square H logo, 11px radius, dark H strokes; 19px bold wordmark.
- Search settings field height 44, radius 12, dark inset fill, subtle border; shortcut badge “Super K”.
- Home active (36px row, teal 14% background, teal text); Control Center and Activity below.
- Group labels CONNECT, DESKTOP, SYSTEM. Entries: Network, Bluetooth, Sound; Displays, Appearance, Windows, Keyboard and mouse; Power, Storage, Privacy and security, About this PC.
- Bottom session chip: teal status dot + “Hyprland with Noctalia”.

## Header

- Greeting adapts to local time (“Good morning”, “Good afternoon”, “Good evening”).
- Date and uptime below in muted text.
- Right side amber attention pill with count, theme toggle, and power action. Attention count must be derived from actual actionable warnings, never sample content.

## System Pulse

- One large card, title + “Open Activity” action.
- 220px three-ring graphic: CPU teal, memory indigo, disk amber; tracks at 13% accent opacity; rounded arc ends.
- Center value: CPU temperature with label, only if a real sensor is found; otherwise a truthful unavailable label.
- Legend: CPU utilization, memory used/total, disk usage; percentages from live providers.
- Bottom inset wells: network throughput and GPU activity/VRAM/temperature. Hide unsupported telemetry or show concise “Unavailable”; never substitute mock values.
- CPU history and network/GPU graphs must use collected samples, not random/demo curves.

## Control Center quick panel

- Compact 2×2 tiles: Wi-Fi, Bluetooth, Focus, Night light.
- On states use solid accent fills (Wi-Fi teal, Bluetooth indigo); off states use dark translucent fill and subtle border.
- Each tile shows provider-reported status and primary toggle/action; click expands a real detail panel.
- Continuous volume and brightness sliders with current device and percentage. Slider changes debounce and verify read-back.
- Now Playing row with actual MPRIS metadata/artwork when available and transport controls only if advertised.
- Unsupported feature must be clearly disabled with concise reason.

## Workspaces

- Card title + live window count.
- Four or more real workspace tiles based on Hyprland snapshot, each with miniature client arrangement preview, workspace name/ID and count.
- Active workspace has teal 2px outline. Empty or unavailable workspaces do not receive fake windows.
- Click selects/focuses a workspace using validated compositor actions.

## Needs Attention

- Updates row only when a real package update provider is detected and queried.
- Firewall row only from a real firewall provider and live state.
- Battery row only on hardware with a battery; charge, estimated remaining time and health only if supported.
- Balanced profile and health must never be hard-coded sample values.

## Interaction and acceptance

- Hover brightens subtly; pressed surfaces darken; focus has a 2px teal ring.
- Motion 120–180ms, respects reduced motion.
- Keyboard navigation, focus visibility, minimum size, fractional scaling and responsive wrapping are required.
- Every control performs a real provider action or is disabled with a reason. Every success is confirmed by read-back.
- Verify screenshot against the owner reference on Arch + Hyprland. Code commit/build alone is not visual or runtime acceptance.
