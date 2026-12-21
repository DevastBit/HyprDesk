extern crate gpui_kit as gpui;

use std::{
    fs,
    path::PathBuf,
    sync::mpsc::{self, Sender, TryRecvError},
    thread,
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};

use gpui::prelude::FluentBuilder;
use gpui_kit::component::{
    ActiveTheme as _, Disableable, IconName, Theme, ThemeMode, ThemeRegistry,
    button::{Button, ButtonVariants as _},
    h_flex,
    input::{Editor, EditorState, Input, InputEvent, InputState},
    scroll::ScrollableElement as _,
    sidebar::{
        Sidebar, SidebarCollapsible, SidebarFooter, SidebarGroup, SidebarHeader, SidebarMenu,
        SidebarMenuItem,
    },
    slider::{Slider, SliderEvent, SliderState},
    v_flex,
};
use gpui_kit::*;
use hyprdesk_core::{
    AudioDevice, BluetoothDevice, ConfigFile, EventStream, HostSnapshot, HyprlandEvent,
    HyprlandIpc, NetworkSnapshot, SavedConnection, WifiNetwork, activate_saved_connection,
    apply_config, close_window, deactivate_saved_connection, discover_provider_capabilities,
    focus_window, forget_bluetooth_device, media_transport, pair_bluetooth_device,
    read_audio_devices, read_backlight_brightness, read_bluetooth_snapshot,
    read_cpu_temperature_celsius, read_default_audio, read_default_audio_source,
    read_disk_snapshot, read_gpu_snapshots, read_host_snapshot, read_media_snapshot,
    read_network_snapshot, read_noctalia_dnd, read_noctalia_theme, read_processes,
    read_runtime_layout, read_saved_connections, read_time_snapshot, read_wifi_snapshot,
    requires_state_refresh, set_backlight_brightness, set_bluetooth_device_connection,
    set_bluetooth_discovery, set_bluetooth_power, set_default_audio_device, set_default_audio_mute,
    set_default_audio_source, set_default_audio_source_mute, set_default_audio_volume,
    set_noctalia_dnd, set_noctalia_theme_mode, set_ntp_enabled, set_runtime_bool_option,
    set_runtime_layout, set_wifi_radio, switch_workspace, validate_config,
};

const EVENT_UI_POLL_INTERVAL: Duration = Duration::from_millis(250);
const EVENT_RECONNECT_DELAY: Duration = Duration::from_secs(2);
const SYSTEM_SAMPLE_INTERVAL: Duration = Duration::from_secs(1);

#[derive(Clone, Copy, PartialEq, Eq)]
enum Page {
    Home,
    Launcher,
    ControlCenter,
    Network,
    Bluetooth,
    Sound,
    InputDevices,
    Integration,
    Display,
    Appearance,
    ThemeStudio,
    LayoutStudio,
    AnimationStudio,
    Windows,
    WindowRules,
    Keybinds,
    ConfigEditor,
    Workspaces,
    Settings,
    BackupRestore,
    Profiles,
    About,
    Diagnostics,
    Activity,
}

impl Page {
    fn title(self) -> &'static str {
        match self {
            Self::Home => "Desktop Overview",
            Self::Launcher => "App Launcher",
            Self::ControlCenter => "Control Center",
            Self::Network => "Network",
            Self::Bluetooth => "Bluetooth",
            Self::Sound => "Audio Studio",
            Self::InputDevices => "Input Devices Studio",
            Self::Integration => "Hyprland Integration Engine",
            Self::Display => "Display",
            Self::Appearance => "Appearance",
            Self::ThemeStudio => "Theme Studio",
            Self::LayoutStudio => "Layout Studio",
            Self::AnimationStudio => "Animation Studio",
            Self::Windows => "Window Studio",
            Self::WindowRules => "Window Rules Studio",
            Self::Keybinds => "Keybind Studio",
            Self::ConfigEditor => "Config Editor",
            Self::Workspaces => "Workspaces",
            Self::Settings => "Settings",
            Self::BackupRestore => "Backup & Restore",
            Self::Profiles => "Profiles",
            Self::About => "About",
            Self::Diagnostics => "Diagnostics",
            Self::Activity => "Activity Center",
        }
    }
}

#[derive(Clone)]
struct WindowEntry {
    class: String,
    title: String,
    workspace: String,
    address: String,
}

#[derive(Clone)]
struct WorkspaceEntry {
    id: u32,
    name: String,
    monitor: String,
    windows: usize,
}

#[derive(Clone)]
struct LiveSnapshot {
    connected: bool,
    status: String,
    version: String,
    monitors: Option<usize>,
    workspaces: Option<usize>,
    windows: Option<usize>,
    monitors_summary: String,
    workspaces_summary: String,
    workspaces_inventory: Vec<WorkspaceEntry>,
    windows_first_address: String,
    windows_summary: String,
    windows_inventory: Vec<WindowEntry>,
}

impl Default for LiveSnapshot {
    fn default() -> Self {
        Self {
            connected: false,
            status: "Waiting for Hyprland IPC".to_owned(),
            version: "—".to_owned(),
            monitors: None,
            workspaces: None,
            windows: None,
            monitors_summary: "No live monitor inventory".to_owned(),
            workspaces_summary: "No live workspace inventory".to_owned(),
            workspaces_inventory: Vec::new(),
            windows_first_address: String::new(),
            windows_summary: "No live client inventory".to_owned(),
            windows_inventory: Vec::new(),
        }
    }
}

fn snapshot_from_ipc(ipc: &HyprlandIpc, event: Option<&str>) -> LiveSnapshot {
    let version_result = ipc.version();
    let monitors_result = ipc.monitors();
    let workspaces_result = ipc.workspaces();
    let clients_result = ipc.clients();

    let monitors = monitors_result
        .as_ref()
        .ok()
        .and_then(|value| value.as_array().map(Vec::len));
    let monitors_summary = monitors_result
        .as_ref()
        .ok()
        .and_then(|value| value.as_array())
        .map(|items| {
            if items.is_empty() {
                return "No monitor outputs reported".to_owned();
            }
            items
                .iter()
                .map(|monitor| {
                    let name = monitor
                        .get("name")
                        .and_then(|value| value.as_str())
                        .unwrap_or("unknown output");
                    let width = monitor
                        .get("width")
                        .and_then(|value| value.as_i64())
                        .unwrap_or(0);
                    let height = monitor
                        .get("height")
                        .and_then(|value| value.as_i64())
                        .unwrap_or(0);
                    let refresh = monitor
                        .get("refreshRate")
                        .and_then(|value| value.as_f64())
                        .map(|value| format!("{value:.2} Hz"))
                        .unwrap_or_else(|| "refresh n/a".to_owned());
                    let scale = monitor
                        .get("scale")
                        .and_then(|value| value.as_f64())
                        .map(|value| format!("{value:.2}x"))
                        .unwrap_or_else(|| "scale n/a".to_owned());
                    format!("{name} · {width}×{height} · {refresh} · {scale}")
                })
                .collect::<Vec<_>>()
                .join("\n")
        })
        .unwrap_or_else(|| "Hyprland monitor inventory unavailable".to_owned());
    let workspaces = workspaces_result
        .as_ref()
        .ok()
        .and_then(|value| value.as_array().map(Vec::len));
    let workspaces_summary = workspaces_result
        .as_ref()
        .ok()
        .and_then(|value| value.as_array())
        .map(|items| {
            if items.is_empty() {
                return "No workspaces reported".to_owned();
            }
            items
                .iter()
                .map(|workspace| {
                    let id = workspace
                        .get("id")
                        .and_then(|value| value.as_i64())
                        .map(|value| value.to_string())
                        .unwrap_or_else(|| "?".to_owned());
                    let name = workspace
                        .get("name")
                        .and_then(|value| value.as_str())
                        .unwrap_or("unnamed");
                    let monitor = workspace
                        .get("monitor")
                        .and_then(|value| value.as_str())
                        .unwrap_or("unknown monitor");
                    let active = workspace
                        .get("windows")
                        .and_then(|value| value.as_i64())
                        .unwrap_or(0);
                    format!("Workspace {id} · {name} · {monitor} · {active} window(s)")
                })
                .collect::<Vec<_>>()
                .join("\n")
        })
        .unwrap_or_else(|| "Hyprland workspace inventory unavailable".to_owned());
    let workspaces_inventory = workspaces_result
        .as_ref()
        .ok()
        .and_then(|value| value.as_array())
        .map(|items| {
            items
                .iter()
                .filter_map(|workspace| {
                    let id = u32::try_from(workspace.get("id")?.as_i64()?).ok()?;
                    Some(WorkspaceEntry {
                        id,
                        name: workspace
                            .get("name")
                            .and_then(|value| value.as_str())
                            .unwrap_or("unnamed")
                            .to_owned(),
                        monitor: workspace
                            .get("monitor")
                            .and_then(|value| value.as_str())
                            .unwrap_or("unknown monitor")
                            .to_owned(),
                        windows: usize::try_from(
                            workspace
                                .get("windows")
                                .and_then(|value| value.as_u64())
                                .unwrap_or(0),
                        )
                        .unwrap_or(0),
                    })
                })
                .collect::<Vec<_>>()
        })
        .unwrap_or_default();
    let windows = clients_result
        .as_ref()
        .ok()
        .and_then(|value| value.as_array().map(Vec::len));
    let windows_first_address = clients_result
        .as_ref()
        .ok()
        .and_then(|value| value.as_array())
        .and_then(|clients| clients.first())
        .and_then(|client| client.get("address"))
        .and_then(|value| value.as_str())
        .unwrap_or("")
        .to_owned();
    let windows_inventory = clients_result
        .as_ref()
        .ok()
        .and_then(|value| value.as_array())
        .map(|clients| {
            clients
                .iter()
                .filter_map(|client| {
                    let address = client.get("address")?.as_str()?.to_owned();
                    if address.is_empty() {
                        return None;
                    }
                    Some(WindowEntry {
                        class: client
                            .get("class")
                            .and_then(|value| value.as_str())
                            .unwrap_or("unknown app")
                            .to_owned(),
                        title: client
                            .get("title")
                            .and_then(|value| value.as_str())
                            .unwrap_or("untitled")
                            .to_owned(),
                        workspace: client
                            .get("workspace")
                            .and_then(|value| value.get("name"))
                            .and_then(|value| value.as_str())
                            .unwrap_or("?")
                            .to_owned(),
                        address,
                    })
                })
                .collect::<Vec<_>>()
        })
        .unwrap_or_default();
    let windows_summary = clients_result
        .as_ref()
        .ok()
        .and_then(|value| value.as_array())
        .map(|clients| {
            if clients.is_empty() {
                return "No open windows".to_owned();
            }
            clients
                .iter()
                .map(|client| {
                    let class = client
                        .get("class")
                        .and_then(|value| value.as_str())
                        .unwrap_or("unknown app");
                    let title = client
                        .get("title")
                        .and_then(|value| value.as_str())
                        .unwrap_or("untitled");
                    let address = client
                        .get("address")
                        .and_then(|value| value.as_str())
                        .unwrap_or("unknown address");
                    let workspace = client
                        .get("workspace")
                        .and_then(|value| value.get("name"))
                        .and_then(|value| value.as_str())
                        .unwrap_or("?");
                    format!("{class} · {title} · workspace {workspace} · {address}")
                })
                .collect::<Vec<_>>()
                .join("\n")
        })
        .unwrap_or_else(|| "Hyprland client inventory unavailable".to_owned());

    let unavailable = usize::from(version_result.is_err())
        + usize::from(monitors.is_none())
        + usize::from(workspaces.is_none())
        + usize::from(windows.is_none());

    let status = match (unavailable, event) {
        (0, Some(name)) => format!(
            "Live · {} monitor(s) · {} workspace(s) · {} window(s) · event: {name}",
            monitors.unwrap_or_default(),
            workspaces.unwrap_or_default(),
            windows.unwrap_or_default()
        ),
        (0, None) => format!(
            "Hyprland event stream connected · {} monitor(s) · {} workspace(s) · {} window(s)",
            monitors.unwrap_or_default(),
            workspaces.unwrap_or_default(),
            windows.unwrap_or_default()
        ),
        (_, Some(name)) => {
            format!("Event {name} received · {unavailable} IPC value(s) unavailable")
        }
        (_, None) => format!("Hyprland connected · {unavailable} IPC value(s) unavailable"),
    };

    LiveSnapshot {
        connected: true,
        status,
        version: version_result.unwrap_or_else(|error| format!("Unavailable: {error}")),
        monitors,
        workspaces,
        windows,
        monitors_summary,
        workspaces_summary,
        workspaces_inventory,
        windows_first_address,
        windows_summary,
        windows_inventory,
    }
}

fn read_live_snapshot() -> LiveSnapshot {
    match HyprlandIpc::discover() {
        Ok(ipc) => snapshot_from_ipc(&ipc, None),
        Err(error) => LiveSnapshot {
            status: format!("Hyprland unavailable: {error}"),
            ..LiveSnapshot::default()
        },
    }
}

fn publish_status(sender: &Sender<LiveSnapshot>, message: String) -> bool {
    sender
        .send(LiveSnapshot {
            connected: false,
            status: message,
            ..LiveSnapshot::default()
        })
        .is_ok()
}

fn run_event_worker(sender: Sender<LiveSnapshot>) {
    loop {
        match HyprlandIpc::discover() {
            Ok(ipc) => match EventStream::connect(&ipc) {
                Ok(mut stream) => {
                    if sender.send(snapshot_from_ipc(&ipc, None)).is_err() {
                        return;
                    }

                    loop {
                        match stream.next_event() {
                            Ok(Some(line)) => {
                                let Some(event) = HyprlandEvent::parse(&line) else {
                                    continue;
                                };

                                if !requires_state_refresh(&event.name) {
                                    continue;
                                }

                                if sender
                                    .send(snapshot_from_ipc(&ipc, Some(&event.name)))
                                    .is_err()
                                {
                                    return;
                                }
                            }
                            Ok(None) => {
                                if !publish_status(
                                    &sender,
                                    "Hyprland event stream ended · reconnecting".to_owned(),
                                ) {
                                    return;
                                }
                                break;
                            }
                            Err(error) => {
                                if !publish_status(
                                    &sender,
                                    format!("Hyprland event stream lost: {error} · reconnecting"),
                                ) {
                                    return;
                                }
                                break;
                            }
                        }
                    }
                }
                Err(error) => {
                    if !publish_status(
                        &sender,
                        format!("Hyprland event socket unavailable: {error} · retrying"),
                    ) {
                        return;
                    }
                }
            },
            Err(error) => {
                if !publish_status(&sender, format!("Hyprland unavailable: {error} · retrying")) {
                    return;
                }
            }
        }

        thread::sleep(EVENT_RECONNECT_DELAY);
    }
}

fn theme_file() -> PathBuf {
    let config_home = std::env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os("HOME").map(|home| PathBuf::from(home).join(".config")))
        .unwrap_or_else(|| PathBuf::from(".config"));
    config_home.join("hyprdesk").join("theme")
}

fn load_light_theme() -> bool {
    fs::read_to_string(theme_file())
        .map(|value| value.trim().eq_ignore_ascii_case("light"))
        .unwrap_or(false)
}

fn save_theme(light: bool) -> Result<(), String> {
    let path = theme_file();
    let parent = path
        .parent()
        .ok_or_else(|| "Invalid theme preference path".to_owned())?;
    fs::create_dir_all(parent).map_err(|error| error.to_string())?;
    fs::write(&path, if light { "light\n" } else { "dark\n" })
        .map_err(|error| format!("Could not save {}: {error}", path.display()))
}

fn read_keybind_inventory() -> Result<(String, String, String), String> {
    let config = ConfigFile::discover().map_err(|error| error.to_string())?;
    let mut seen_chords = std::collections::HashSet::new();
    let mut conflicts = Vec::new();
    let entries = config
        .content
        .lines()
        .enumerate()
        .filter_map(|(index, line)| {
            let trimmed = line.trim();
            if trimmed.starts_with('#') {
                return None;
            }
            let (directive, value) = trimmed.split_once('=')?;
            let directive = directive.trim();
            if !matches!(
                directive,
                "bind" | "bindl" | "bindr" | "bindm" | "bindd" | "bindn" | "binde" | "bindc"
            ) {
                return None;
            }
            let fields: Vec<_> = value.splitn(4, ',').map(str::trim).collect();
            let chord = if fields.len() >= 2 {
                format!(
                    "{}+{}",
                    fields[0].to_ascii_lowercase(),
                    fields[1].to_ascii_lowercase()
                )
            } else {
                String::new()
            };
            let duplicate = !chord.is_empty() && !seen_chords.insert(chord.clone());
            if duplicate {
                conflicts.push(format!("line {} repeats chord {}", index + 1, chord));
            }
            Some(format!(
                "{}: {}{}",
                index + 1,
                trimmed,
                if duplicate {
                    "  [POSSIBLE CONFLICT]"
                } else {
                    ""
                }
            ))
        })
        .collect::<Vec<_>>();
    let result = if entries.is_empty() {
        "No hyprlang bind directives found. Lua configs need the Lua-aware parser.".to_owned()
    } else {
        entries.join("\n")
    };
    let conflict_report = if conflicts.is_empty() {
        "No duplicate chords detected in parsed hyprlang binds".to_owned()
    } else {
        conflicts.join("\n")
    };
    let validation = validate_config(&config.path)
        .map(|report| {
            let diagnostics = if report.is_empty() || report.eq_ignore_ascii_case("no errors") {
                "Hyprland reports no config errors".to_owned()
            } else {
                report
            };
            format!("{}\n{}", diagnostics, conflict_report)
        })
        .unwrap_or_else(|error| format!("Config validation failed: {error}\n{}", conflict_report));
    Ok((config.path.display().to_string(), result, validation))
}

fn metric_card(
    title: &'static str,
    value: String,
    detail: &'static str,
    cx: &Context<HyprDesk>,
) -> impl IntoElement {
    v_flex()
        .flex_1()
        .min_w_0()
        .gap_2()
        .p_4()
        .rounded(px(16.))
        .bg(cx.theme().popover)
        .border_1()
        .border_color(cx.theme().border)
        .child(
            div()
                .text_xs()
                .font_weight(FontWeight::BOLD)
                .text_color(cx.theme().muted_foreground)
                .child(title),
        )
        .child(
            div()
                .text_2xl()
                .font_weight(FontWeight::BOLD)
                .text_color(cx.theme().foreground)
                .child(value),
        )
        .child(
            div()
                .text_xs()
                .text_color(cx.theme().muted_foreground)
                .child(detail),
        )
}

fn info_panel(title: &'static str, description: &str, cx: &Context<HyprDesk>) -> impl IntoElement {
    v_flex()
        .flex_1()
        .gap_2()
        .p_5()
        .rounded(px(16.))
        .bg(cx.theme().popover)
        .border_1()
        .border_color(cx.theme().border)
        .child(
            div()
                .font_weight(FontWeight::SEMIBOLD)
                .text_color(cx.theme().foreground)
                .child(title),
        )
        .child(
            div()
                .text_sm()
                .text_color(cx.theme().muted_foreground)
                .child(description.to_owned()),
        )
}

#[derive(Clone)]
struct SystemSnapshot {
    memory_used: String,
    memory_total: String,
    memory_percent: String,
    swap_used: String,
    swap_total: String,
    cpu_percent: String,
    uptime: String,
    battery: String,
    processes: String,
    process_inventory: Vec<hyprdesk_core::ProcessSnapshot>,
    gpu: String,
    network_rx_rate: String,
    network_tx_rate: String,
    network_total_bytes_per_sec: Option<u64>,
    cpu_temperature: String,
    disk_percent: String,
    disk_used: String,
    disk_total: String,
    greeting: String,
    local_date: String,
    updates_status: String,
    firewall_status: String,
    status: String,
}

impl Default for SystemSnapshot {
    fn default() -> Self {
        Self {
            memory_used: "—".to_owned(),
            memory_total: "—".to_owned(),
            memory_percent: "—".to_owned(),
            swap_used: "—".to_owned(),
            swap_total: "—".to_owned(),
            cpu_percent: "—".to_owned(),
            uptime: "—".to_owned(),
            battery: "No battery detected".to_owned(),
            processes: "Waiting for process sample…".to_owned(),
            process_inventory: Vec::new(),
            gpu: "GPU telemetry not sampled".to_owned(),
            network_rx_rate: "Unavailable".to_owned(),
            network_tx_rate: "Unavailable".to_owned(),
            network_total_bytes_per_sec: None,
            cpu_temperature: "Unavailable".to_owned(),
            disk_percent: "Unavailable".to_owned(),
            disk_used: "Unavailable".to_owned(),
            disk_total: "Unavailable".to_owned(),
            greeting: "Welcome back".to_owned(),
            local_date: "Date unavailable".to_owned(),
            updates_status: "Not queried".to_owned(),
            firewall_status: "Not queried".to_owned(),
            status: "Collecting Linux telemetry…".to_owned(),
        }
    }
}

fn read_attention_status() -> (String, String) {
    let updates = match hyprdesk_core::providers::command_output_timeout(
        "pacman",
        &["-Qu"],
        Duration::from_secs(5),
    ) {
        Ok(output) if output.status.success() => {
            let count = String::from_utf8_lossy(&output.stdout)
                .lines()
                .filter(|line| !line.trim().is_empty())
                .count();
            if count == 0 {
                "No updates in local sync database".to_owned()
            } else {
                format!("{count} updates · local sync database")
            }
        }
        Ok(output) => format!(
            "Unavailable · {}",
            String::from_utf8_lossy(&output.stderr).trim()
        ),
        Err(error) => format!("Unavailable · pacman query failed: {error}"),
    };
    let mut active = Vec::new();
    let mut known = 0;
    for service in ["firewalld", "ufw", "nftables"] {
        if let Ok(output) = hyprdesk_core::providers::command_output_timeout(
            "systemctl",
            &["is-active", service],
            Duration::from_secs(3),
        ) {
            let state = String::from_utf8_lossy(&output.stdout).trim().to_owned();
            if state == "active" {
                active.push(service);
                known += 1;
            } else if state == "inactive" || state == "failed" {
                known += 1;
            }
        }
    }
    let firewall = if !active.is_empty() {
        format!("Active managed service: {}", active.join(", "))
    } else if known == 3 {
        "No active managed firewall service".to_owned()
    } else {
        "Unavailable · managed firewall state not detected".to_owned()
    };
    (updates, firewall)
}

fn read_local_clock() -> (String, String) {
    let output = hyprdesk_core::providers::command_output_timeout(
        "date",
        &["+%H|%A, %d %B"],
        Duration::from_secs(2),
    );
    let Ok(output) = output else {
        return ("Welcome back".to_owned(), "Date unavailable".to_owned());
    };
    if !output.status.success() {
        return ("Welcome back".to_owned(), "Date unavailable".to_owned());
    }
    let value = String::from_utf8_lossy(&output.stdout);
    let Some((hour, date)) = value.trim().split_once('|') else {
        return ("Welcome back".to_owned(), "Date unavailable".to_owned());
    };
    let greeting = match hour.parse::<u8>().ok() {
        Some(5..=11) => "Good morning",
        Some(12..=17) => "Good afternoon",
        Some(18..=22) => "Good evening",
        Some(_) => "Good night",
        None => "Welcome back",
    };
    (greeting.to_owned(), date.to_owned())
}

fn format_bytes(bytes: u64) -> String {
    const UNITS: [&str; 4] = ["B", "KiB", "MiB", "GiB"];
    let mut value = bytes as f64;
    let mut unit = 0;
    while value >= 1024.0 && unit < UNITS.len() - 1 {
        value /= 1024.0;
        unit += 1;
    }
    if unit == 0 {
        format!("{bytes} B")
    } else {
        format!("{value:.1} {}", UNITS[unit])
    }
}

fn format_bytes_per_second(bytes: u64) -> String {
    if bytes >= 1_048_576 {
        format!("{:.1} MiB/s", bytes as f64 / 1_048_576.0)
    } else if bytes >= 1_024 {
        format!("{:.1} KiB/s", bytes as f64 / 1_024.0)
    } else {
        format!("{bytes} B/s")
    }
}

fn percent_value(value: &str) -> Option<u8> {
    value
        .trim()
        .strip_suffix('%')?
        .parse::<f32>()
        .ok()
        .filter(|number| number.is_finite() && (0.0..=100.0).contains(number))
        .map(|number| number.round() as u8)
}

#[cfg(test)]
mod home_telemetry_tests {
    use super::percent_value;

    #[test]
    fn percent_value_accepts_finite_values_in_range() {
        assert_eq!(percent_value("0.0%"), Some(0));
        assert_eq!(percent_value("42.6%"), Some(43));
        assert_eq!(percent_value("100.0%"), Some(100));
    }

    #[test]
    fn percent_value_rejects_unavailable_malformed_and_out_of_range_values() {
        assert_eq!(percent_value("Sampling…"), None);
        assert_eq!(percent_value("—"), None);
        assert_eq!(percent_value("NaN%"), None);
        assert_eq!(percent_value("101.0%"), None);
        assert_eq!(percent_value("-1.0%"), None);
    }
}

fn format_kib(kib: u64) -> String {
    format!("{:.1} GiB", kib as f64 / 1024.0 / 1024.0)
}

fn system_snapshot_from_host(
    host: &HostSnapshot,
    previous_cpu: Option<&hyprdesk_core::CpuSnapshot>,
    processes: String,
    process_inventory: Vec<hyprdesk_core::ProcessSnapshot>,
) -> SystemSnapshot {
    let memory_percent = if host.memory.total_kib == 0 {
        "—".to_owned()
    } else {
        format!(
            "{:.1}%",
            host.memory.used_kib as f64 / host.memory.total_kib as f64 * 100.0
        )
    };
    let swap_used = host
        .memory
        .swap_total_kib
        .saturating_sub(host.memory.swap_free_kib);
    let cpu_percent = previous_cpu
        .and_then(|previous| host.cpu.utilization_since(previous))
        .map(|value| format!("{value:.1}%"))
        .unwrap_or_else(|| "Sampling…".to_owned());
    let uptime = format!(
        "{}d {:02}h {:02}m",
        host.uptime_seconds / 86400,
        (host.uptime_seconds / 3600) % 24,
        (host.uptime_seconds / 60) % 60
    );
    let battery = if host.batteries.is_empty() {
        "No battery/UPS detected".to_owned()
    } else {
        host.batteries
            .iter()
            .map(|item| {
                format!(
                    "{}: {}{}",
                    item.name,
                    item.capacity_percent
                        .map(|value| format!("{value}%"))
                        .unwrap_or_else(|| "unknown charge".to_owned()),
                    item.status
                        .as_ref()
                        .map(|value| format!(" · {value}"))
                        .unwrap_or_default()
                )
            })
            .collect::<Vec<_>>()
            .join(" | ")
    };
    SystemSnapshot {
        memory_used: format_kib(host.memory.used_kib),
        memory_total: format_kib(host.memory.total_kib),
        memory_percent,
        swap_used: format_kib(swap_used),
        swap_total: format_kib(host.memory.swap_total_kib),
        cpu_percent,
        uptime,
        battery,
        processes,
        process_inventory,
        gpu: "Sampling GPU telemetry…".to_owned(),
        network_rx_rate: "Sampling network…".to_owned(),
        network_tx_rate: "Sampling network…".to_owned(),
        network_total_bytes_per_sec: None,
        cpu_temperature: "Sampling CPU thermal sensor…".to_owned(),
        disk_percent: "Sampling disk usage…".to_owned(),
        disk_used: "Unavailable".to_owned(),
        disk_total: "Unavailable".to_owned(),
        greeting: "Welcome back".to_owned(),
        local_date: "Date unavailable".to_owned(),
        updates_status: "Checking package database…".to_owned(),
        firewall_status: "Checking managed firewall services…".to_owned(),
        status: "Live data from procfs/sysfs · sampled every second".to_owned(),
    }
}

struct HyprDesk {
    page: Page,
    standalone_page: bool,
    light_theme: bool,
    preference_notice: String,
    snapshot: LiveSnapshot,
    system_snapshot: SystemSnapshot,
    audio_slider: Entity<SliderState>,
    brightness_slider: Entity<SliderState>,
    gpu_history: Vec<u8>,
    network_history: Vec<u64>,
    wifi_status: String,
    wifi_radio: String,
    wifi_networks: String,
    wifi_device_status: String,
    wifi_scan: Vec<WifiNetwork>,
    wifi_saved_profiles: String,
    wifi_first_profile: String,
    wifi_profiles: Vec<SavedConnection>,
    bluetooth_status: String,
    bluetooth_powered: String,
    bluetooth_devices: String,
    bluetooth_inventory: Vec<BluetoothDevice>,
    bluetooth_known_devices: String,
    bluetooth_first_address: String,
    bluetooth_forget_pending: String,
    audio_status: String,
    audio_volume: String,
    audio_muted: String,
    microphone_muted: String,
    audio_devices: String,
    audio_first_sink: Option<u32>,
    audio_inventory: Vec<AudioDevice>,
    media_status: String,
    media_metadata: String,
    media_title: String,
    media_artist: String,
    media_album: String,
    media_player: String,
    hypr_option_status: String,
    brightness_status: String,
    brightness_percent: String,
    noctalia_status: String,
    noctalia_mode: String,
    noctalia_palette: String,
    time_status: String,
    timezone: String,
    ntp_status: String,
    dnd_status: String,
    dnd_enabled: String,
    keybind_config_path: String,
    keybind_inventory: String,
    keybind_status: String,
    keybind_validation: String,
    window_rules_path: String,
    window_rules_inventory: String,
    window_rules_status: String,
    process_sort_name: bool,
    activity_log: Vec<String>,
    launcher_search: Entity<InputState>,
    launcher_category: String,
    launcher_favorites: Vec<String>,
    launcher_entries: Vec<(String, PathBuf, Vec<String>)>,
    backup_status: String,
    profile_status: String,
    runtime_option_status: String,
    layout_status: String,
    profile_name_input: Entity<InputState>,
    config_editor: Entity<EditorState>,
    config_editor_status: String,
    config_editor_loaded: bool,
    _event_worker_task: thread::JoinHandle<()>,
    _event_ui_task: Task<()>,
    _system_worker_task: thread::JoinHandle<()>,
    _system_ui_task: Task<()>,
}

impl HyprDesk {
    fn new(window: &mut Window, cx: &mut Context<Self>, light_theme: bool) -> Self {
        let (sender, receiver) = mpsc::channel();
        let (system_sender, system_receiver) = mpsc::channel();
        let launcher_search =
            cx.new(|cx| InputState::new(window, cx).placeholder("Search applications…"));
        let profile_name_input =
            cx.new(|cx| InputState::new(window, cx).placeholder("New profile name"));
        let (config_editor_content, config_editor_status) = match ConfigFile::discover() {
            Ok(config) => (
                config.content,
                format!("Loaded · {}", config.path.display()),
            ),
            Err(error) => (
                String::new(),
                format!("Config editor unavailable · {error}"),
            ),
        };
        let config_editor_loaded = config_editor_status.starts_with("Loaded ·");
        let (window_rules_path, window_rules_inventory) = match ConfigFile::discover() {
            Ok(config) => (
                config.path.display().to_string(),
                window_rule_inventory(&config.content),
            ),
            Err(error) => ("Unavailable".to_owned(), error.to_string()),
        };
        let config_editor = cx.new(|cx| {
            EditorState::new(window, cx)
                .line_number(true)
                .folding(true)
                .default_value(config_editor_content)
        });
        cx.subscribe(&config_editor, |view, _, event: &InputEvent, cx| {
            if matches!(event, InputEvent::Change) {
                view.config_editor_status =
                    "Unsaved edits · Apply creates a backup, reloads Hyprland and verifies IPC"
                        .to_owned();
                cx.notify();
            }
        })
        .detach();
        cx.subscribe(&profile_name_input, |_view, _, event: &InputEvent, cx| {
            if matches!(event, InputEvent::Change) {
                cx.notify();
            }
        })
        .detach();
        cx.subscribe(&launcher_search, |_view, state, event: &InputEvent, cx| {
            if matches!(event, InputEvent::Change) {
                let _query = state.read(cx).value();
                cx.notify();
            }
        })
        .detach();
        let audio_initial = read_default_audio()
            .ok()
            .map(|snapshot| (snapshot.volume * 100.0).clamp(0.0, 150.0))
            .unwrap_or(50.0);
        let brightness_initial = read_backlight_brightness()
            .ok()
            .map(|snapshot| snapshot.percent as f32)
            .unwrap_or(50.0);
        let audio_slider = cx.new(|_| {
            SliderState::new()
                .min(0.0)
                .max(150.0)
                .step(1.0)
                .default_value(audio_initial)
        });
        let brightness_slider = cx.new(|_| {
            SliderState::new()
                .min(0.0)
                .max(100.0)
                .step(1.0)
                .default_value(brightness_initial)
        });
        cx.subscribe(
            &audio_slider,
            |view, _, event: &SliderEvent, cx| match event {
                SliderEvent::Change(_) => cx.notify(),
                SliderEvent::Release(value) => {
                    view.set_audio_volume_absolute(value.start().round() as u8, cx)
                }
            },
        )
        .detach();
        cx.subscribe(
            &brightness_slider,
            |view, _, event: &SliderEvent, cx| match event {
                SliderEvent::Change(_) => cx.notify(),
                SliderEvent::Release(value) => {
                    view.set_brightness(value.start().round().clamp(0.0, 100.0) as u8, cx)
                }
            },
        )
        .detach();

        let event_worker_task = thread::spawn(move || run_event_worker(sender));

        let system_worker_task = thread::spawn(move || {
            let mut previous_cpu = None;
            let mut previous_network: Option<(NetworkSnapshot, Instant)> = None;
            let mut local_clock = read_local_clock();
            let mut local_clock_updated = Instant::now();
            let mut attention_status = read_attention_status();
            let mut attention_updated = Instant::now();
            let mut disk_status = read_disk_snapshot();
            let mut disk_updated = Instant::now();
            let mut process_summary = "Sampling processes…".to_owned();
            let mut process_inventory = Vec::new();
            let mut process_sample_counter = 0_u8;
            loop {
                process_sample_counter = process_sample_counter.wrapping_add(1);
                if process_sample_counter % 5 == 0 {
                    match read_processes(20) {
                        Ok(processes) => {
                            process_inventory = processes;
                            process_summary = process_inventory
                                .iter()
                                .map(|process| {
                                    format!(
                                        "PID {} · {} · {} · UID {} · {}",
                                        process.pid,
                                        process.name,
                                        process
                                            .resident_kib
                                            .map(|value| format_kib(value))
                                            .unwrap_or_else(|| "RSS n/a".to_owned()),
                                        process
                                            .uid
                                            .map(|value| value.to_string())
                                            .unwrap_or_else(|| "n/a".to_owned()),
                                        process.state.as_deref().unwrap_or("state n/a")
                                    )
                                })
                                .collect::<Vec<_>>()
                                .join("\n");
                        }
                        Err(error) => {
                            process_inventory.clear();
                            process_summary = format!("Process inventory unavailable: {error}");
                        }
                    }
                }
                match read_host_snapshot() {
                    Ok(host) => {
                        let snapshot = system_snapshot_from_host(
                            &host,
                            previous_cpu.as_ref(),
                            process_summary.clone(),
                            process_inventory.clone(),
                        );
                        let mut snapshot = snapshot;
                        if local_clock_updated.elapsed() >= Duration::from_secs(60) {
                            local_clock = read_local_clock();
                            local_clock_updated = Instant::now();
                        }
                        snapshot.greeting = local_clock.0.clone();
                        snapshot.local_date = local_clock.1.clone();
                        if attention_updated.elapsed() >= Duration::from_secs(300) {
                            attention_status = read_attention_status();
                            attention_updated = Instant::now();
                        }
                        snapshot.updates_status = attention_status.0.clone();
                        snapshot.firewall_status = attention_status.1.clone();
                        if disk_updated.elapsed() >= Duration::from_secs(60) {
                            disk_status = read_disk_snapshot();
                            disk_updated = Instant::now();
                        }
                        match &disk_status {
                            Ok(disk) => {
                                snapshot.disk_percent = format!("{}%", disk.used_percent);
                                snapshot.disk_used = format_bytes(disk.used_bytes);
                                snapshot.disk_total = format_bytes(disk.total_bytes);
                            }
                            Err(error) => {
                                snapshot.disk_percent = format!("Unavailable · {error}");
                                snapshot.disk_used = "Unavailable".to_owned();
                                snapshot.disk_total = "Unavailable".to_owned();
                            }
                        }
                        snapshot.cpu_temperature = read_cpu_temperature_celsius()
                            .map(|value| format!("{value:.0}°C"))
                            .unwrap_or_else(|| {
                                "Unavailable · no recognized CPU thermal sensor".to_owned()
                            });
                        match read_network_snapshot() {
                            Ok(network) => {
                                let now = Instant::now();
                                if let Some((previous, previous_at)) = previous_network.as_ref() {
                                    let elapsed =
                                        now.duration_since(*previous_at).as_secs_f64().max(0.001);
                                    let rx = network
                                        .received_bytes
                                        .saturating_sub(previous.received_bytes);
                                    let tx = network
                                        .transmitted_bytes
                                        .saturating_sub(previous.transmitted_bytes);
                                    let rx_rate = (rx as f64 / elapsed).round() as u64;
                                    let tx_rate = (tx as f64 / elapsed).round() as u64;
                                    snapshot.network_rx_rate = format_bytes_per_second(rx_rate);
                                    snapshot.network_tx_rate = format_bytes_per_second(tx_rate);
                                    snapshot.network_total_bytes_per_sec =
                                        Some(rx_rate.saturating_add(tx_rate));
                                }
                                previous_network = Some((network, now));
                            }
                            Err(error) => {
                                snapshot.network_rx_rate = format!("Unavailable · {error}");
                                snapshot.network_tx_rate = "Unavailable".to_owned();
                                snapshot.network_total_bytes_per_sec = None;
                            }
                        }
                        let gpu_data = read_gpu_snapshots();
                        snapshot.gpu = if gpu_data.is_empty() {
                            "No supported GPU sysfs metrics found".to_owned()
                        } else {
                            gpu_data
                                .iter()
                                .map(|gpu| {
                                    let busy = gpu
                                        .busy_percent
                                        .map(|value| format!("{}% busy", value))
                                        .unwrap_or_else(|| "busy n/a".to_owned());
                                    let vram = gpu
                                        .vram_used_bytes
                                        .zip(gpu.vram_total_bytes)
                                        .map(|(used, total)| {
                                            format!(
                                                "{:.1}/{:.1} GiB VRAM",
                                                used as f64 / 1073741824.0,
                                                total as f64 / 1073741824.0
                                            )
                                        })
                                        .unwrap_or_else(|| "VRAM n/a".to_owned());
                                    let temps = gpu
                                        .temperatures_millidegrees
                                        .iter()
                                        .map(|(label, value)| {
                                            format!("{label}: {:.1}°C", *value as f64 / 1000.0)
                                        })
                                        .collect::<Vec<_>>()
                                        .join(", ");
                                    format!(
                                        "{} · {} · {} · {}",
                                        gpu.name,
                                        busy,
                                        vram,
                                        if temps.is_empty() {
                                            "temperature n/a"
                                        } else {
                                            &temps
                                        }
                                    )
                                })
                                .collect::<Vec<_>>()
                                .join("\n")
                        };
                        previous_cpu = Some(host.cpu.clone());
                        if system_sender.send(snapshot).is_err() {
                            return;
                        }
                    }
                    Err(error) => {
                        if system_sender
                            .send(SystemSnapshot {
                                status: format!("Linux telemetry unavailable: {error}"),
                                ..SystemSnapshot::default()
                            })
                            .is_err()
                        {
                            return;
                        }
                    }
                }
                thread::sleep(SYSTEM_SAMPLE_INTERVAL);
            }
        });

        let system_ui_task = cx.spawn(async move |this, cx| {
            loop {
                loop {
                    match system_receiver.try_recv() {
                        Ok(snapshot) => {
                            if this
                                .update(cx, |view, cx| {
                                    if let Some(value) =
                                        snapshot.gpu.split(" · ").find_map(|part| {
                                            part.strip_suffix("% busy")
                                                .and_then(|text| text.parse::<u8>().ok())
                                        })
                                    {
                                        view.gpu_history.push(value.min(100));
                                        if view.gpu_history.len() > 60 {
                                            view.gpu_history.remove(0);
                                        }
                                    }
                                    if let Some(value) = snapshot.network_total_bytes_per_sec {
                                        view.network_history.push(value);
                                        if view.network_history.len() > 60 {
                                            view.network_history.remove(0);
                                        }
                                    }
                                    view.system_snapshot = snapshot;
                                    cx.notify();
                                })
                                .is_err()
                            {
                                return;
                            }
                        }
                        Err(TryRecvError::Empty) => break,
                        Err(TryRecvError::Disconnected) => return,
                    }
                }
                cx.background_executor().timer(EVENT_UI_POLL_INTERVAL).await;
            }
        });

        let event_ui_task = cx.spawn(async move |this, cx| {
            loop {
                loop {
                    match receiver.try_recv() {
                        Ok(snapshot) => {
                            if this
                                .update(cx, |view, cx| {
                                    if view.snapshot.connected != snapshot.connected {
                                        view.activity_log.push(if snapshot.connected {
                                            "Hyprland IPC connected".to_owned()
                                        } else {
                                            "Hyprland IPC disconnected".to_owned()
                                        });
                                    }
                                    if view.snapshot.workspaces != snapshot.workspaces {
                                        view.activity_log.push(format!(
                                            "Workspace inventory changed · {} available",
                                            snapshot
                                                .workspaces
                                                .map(|value| value.to_string())
                                                .unwrap_or_else(|| "unavailable".to_owned())
                                        ));
                                    }
                                    if view.snapshot.windows != snapshot.windows {
                                        view.activity_log.push(format!(
                                            "Window inventory changed · {} clients",
                                            snapshot
                                                .windows
                                                .map(|value| value.to_string())
                                                .unwrap_or_else(|| "unavailable".to_owned())
                                        ));
                                    }
                                    if view.snapshot.status != snapshot.status && snapshot.connected
                                    {
                                        view.activity_log
                                            .push(format!("Hyprland update · {}", snapshot.status));
                                    }
                                    let excess = view.activity_log.len().saturating_sub(8);
                                    if excess > 0 {
                                        view.activity_log.drain(..excess);
                                    }
                                    view.snapshot = snapshot;
                                    cx.notify();
                                })
                                .is_err()
                            {
                                return;
                            }
                        }
                        Err(TryRecvError::Empty) => break,
                        Err(TryRecvError::Disconnected) => return,
                    }
                }

                cx.background_executor().timer(EVENT_UI_POLL_INTERVAL).await;
            }
        });

        Self {
            page: Page::Home,
            standalone_page: false,
            light_theme,
            preference_notice: format!("Preference file: {}", theme_file().display()),
            snapshot: LiveSnapshot {
                status: "Connecting to Hyprland event stream…".to_owned(),
                ..LiveSnapshot::default()
            },
            system_snapshot: SystemSnapshot::default(),
            audio_slider,
            brightness_slider,
            gpu_history: Vec::new(),
            network_history: Vec::new(),
            wifi_status: "Not queried yet · NetworkManager provider required".to_owned(),
            wifi_radio: "—".to_owned(),
            wifi_networks: "—".to_owned(),
            wifi_device_status: "Interface inventory not queried".to_owned(),
            wifi_scan: Vec::new(),
            wifi_saved_profiles: "Saved profile inventory not queried".to_owned(),
            wifi_first_profile: String::new(),
            wifi_profiles: Vec::new(),
            bluetooth_status: "Not queried yet · BlueZ provider required".to_owned(),
            bluetooth_powered: "—".to_owned(),
            bluetooth_devices: "—".to_owned(),
            bluetooth_inventory: Vec::new(),
            bluetooth_known_devices: "No discovered devices".to_owned(),
            bluetooth_first_address: String::new(),
            bluetooth_forget_pending: String::new(),
            audio_status: "Not queried yet · wpctl provider required".to_owned(),
            audio_volume: "—".to_owned(),
            audio_muted: "—".to_owned(),
            microphone_muted: "—".to_owned(),
            audio_devices: "Device inventory not queried".to_owned(),
            audio_first_sink: None,
            audio_inventory: Vec::new(),
            media_status: "Not queried yet · MPRIS provider required".to_owned(),
            media_metadata: "No player data".to_owned(),
            media_title: "Nothing playing".to_owned(),
            media_artist: "—".to_owned(),
            media_album: "—".to_owned(),
            media_player: "—".to_owned(),
            hypr_option_status: "Runtime changes apply only to the current Hyprland session"
                .to_owned(),
            brightness_status: "Not queried yet · brightnessctl provider required".to_owned(),
            brightness_percent: "—".to_owned(),
            noctalia_status: "Not queried yet · noctalia CLI optional".to_owned(),
            noctalia_mode: "—".to_owned(),
            noctalia_palette: "—".to_owned(),
            time_status: "Not queried yet · timedatectl optional".to_owned(),
            timezone: "—".to_owned(),
            ntp_status: "—".to_owned(),
            dnd_status: "Not queried yet · Noctalia IPC optional".to_owned(),
            dnd_enabled: "—".to_owned(),
            keybind_config_path: "Not queried".to_owned(),
            keybind_inventory: "Press refresh to read current Hyprland config".to_owned(),
            keybind_status: "Read-only inventory; no config changes made".to_owned(),
            keybind_validation: "Not validated yet".to_owned(),
            window_rules_path,
            window_rules_inventory,
            window_rules_status: "Loaded from active config · rule inventory is read-only"
                .to_owned(),
            process_sort_name: false,
            activity_log: vec!["HyprDesk started · waiting for live compositor events".to_owned()],
            launcher_search,
            launcher_category: "All Apps".to_owned(),
            launcher_favorites: read_launcher_favorites(),
            launcher_entries: read_desktop_entries(),
            backup_status: "Hyprland config backups are available here".to_owned(),
            profile_status: "Save a named snapshot of the current Hyprland config".to_owned(),
            runtime_option_status:
                "Runtime options are applied through the allowlisted Hyprland IPC keyword interface"
                    .to_owned(),
            layout_status: "Layout not queried".to_owned(),
            profile_name_input,
            config_editor,
            config_editor_status,
            config_editor_loaded,
            _event_worker_task: event_worker_task,
            _event_ui_task: event_ui_task,
            _system_worker_task: system_worker_task,
            _system_ui_task: system_ui_task,
        }
    }

    fn toggle_launcher_favorite(&mut self, name: String, cx: &mut Context<Self>) {
        if let Some(index) = self
            .launcher_favorites
            .iter()
            .position(|item| item == &name)
        {
            self.launcher_favorites.remove(index);
            self.preference_notice = format!("Removed {name} from launcher favorites");
        } else {
            self.launcher_favorites.push(name.clone());
            self.preference_notice = format!("Added {name} to launcher favorites");
        }
        let excess = self.launcher_favorites.len().saturating_sub(20);
        if excess > 0 {
            self.launcher_favorites.drain(..excess);
        }
        if let Some(path) = launcher_favorites_path() {
            if let Some(parent) = path.parent() {
                let _ = fs::create_dir_all(parent);
            }
            let contents = self.launcher_favorites.join("\n");
            if let Err(error) = fs::write(&path, contents) {
                self.preference_notice =
                    format!("Favorite changed in session; save failed: {error}");
            }
        } else {
            self.preference_notice = "Favorite changed in session; HOME is unavailable".to_owned();
        }
        cx.notify();
    }

    fn launch_desktop_entry(&mut self, path: PathBuf, cx: &mut Context<Self>) {
        self.preference_notice = format!(
            "Launching {}…",
            path.file_name()
                .and_then(|value| value.to_str())
                .unwrap_or("application")
        );
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move {
                    let path_arg = path
                        .to_str()
                        .ok_or_else(|| "Desktop entry path is not valid UTF-8".to_owned())?;
                    hyprdesk_core::providers::command_output_timeout(
                        "gio",
                        &["launch", path_arg],
                        Duration::from_secs(10),
                    )
                    .map_err(|error| error.to_string())
                    .and_then(|output| {
                        if output.status.success() {
                            Ok(())
                        } else {
                            Err(String::from_utf8_lossy(&output.stderr).trim().to_owned())
                        }
                    })
                })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.preference_notice = match result {
                    Ok(()) => "Desktop entry launched via GIO".to_owned(),
                    Err(error) => format!("Application launch failed: {error}"),
                };
                cx.notify();
            });
        })
        .detach();
    }

    fn refresh_window_rules(&mut self, cx: &mut Context<Self>) {
        self.window_rules_status = "Reading active Hyprland config…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx.background_spawn(async move {
                ConfigFile::discover().map(|config| (
                    config.path.display().to_string(),
                    window_rule_inventory(&config.content),
                )).map_err(|error| error.to_string())
            }).await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok((path, inventory)) => {
                        view.window_rules_path = path;
                        view.window_rules_inventory = inventory;
                        view.window_rules_status = "Refreshed · read-only inventory; apply edits through guarded Config Studio".to_owned();
                    }
                    Err(error) => view.window_rules_status = format!("Config read failed: {error}"),
                }
                cx.notify();
            });
        }).detach();
    }

    fn refresh_keybind_inventory(&mut self, cx: &mut Context<Self>) {
        self.keybind_status = "Reading current Hyprland config and diagnostics…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { read_keybind_inventory() })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok((path, bindings, validation)) => {
                        view.keybind_config_path = path;
                        view.keybind_inventory = bindings;
                        view.keybind_validation = validation;
                        view.keybind_status =
                            "Config read complete · inventory is read-only".to_owned();
                    }
                    Err(error) => view.keybind_status = format!("Config read failed: {error}"),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn focus_window_address(&mut self, address: String, cx: &mut Context<Self>) {
        self.snapshot.status = format!("Focusing window {address}…");
        cx.notify();
        let worker_address = address.clone();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { focus_window(&worker_address) })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.snapshot.status = match result {
                    Ok(()) => format!("Focused window {address}"),
                    Err(error) => format!("Window focus failed: {error}"),
                };
                cx.notify();
            });
        })
        .detach();
    }

    fn close_window_address(&mut self, address: String, cx: &mut Context<Self>) {
        self.snapshot.status = format!("Closing window {address}…");
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { close_window(&address) })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.snapshot = match result {
                    Ok(()) => read_live_snapshot(),
                    Err(error) => LiveSnapshot {
                        status: format!("Window close failed: {error}"),
                        ..view.snapshot.clone()
                    },
                };
                cx.notify();
            });
        })
        .detach();
    }

    fn switch_to_workspace(&mut self, workspace: u32, cx: &mut Context<Self>) {
        self.snapshot.status = format!("Switching to workspace {workspace}…");
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { switch_workspace(workspace) })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.snapshot = match result {
                    Ok(()) => read_live_snapshot(),
                    Err(error) => LiveSnapshot {
                        status: format!("Workspace switch failed: {error}"),
                        ..view.snapshot.clone()
                    },
                };
                cx.notify();
            });
        })
        .detach();
    }

    fn nav_item(
        &self,
        page: Page,
        title: &'static str,
        icon: IconName,
        cx: &mut Context<Self>,
    ) -> SidebarMenuItem {
        SidebarMenuItem::new(title)
            .icon(icon)
            .active(self.page == page)
            .on_click(cx.listener(move |view, _, _, cx| {
                view.page = page;
                cx.notify();
            }))
    }

    fn render_sidebar(&self, cx: &mut Context<Self>) -> impl IntoElement {
        Sidebar::new("hyprdesk-sidebar")
            .collapsible(SidebarCollapsible::None)
            .w(px(240.))
            .header(
                SidebarHeader::new().child(
                    h_flex()
                        .items_center()
                        .gap_3()
                        .child(
                            div()
                                .size_10()
                                .rounded(px(13.))
                                .bg(cx.theme().primary)
                                .text_color(cx.theme().primary_foreground)
                                .items_center()
                                .justify_center()
                                .font_weight(FontWeight::BOLD)
                                .child("H"),
                        )
                        .child(
                            v_flex()
                                .gap_0()
                                .child(
                                    div()
                                        .font_weight(FontWeight::BOLD)
                                        .text_color(cx.theme().foreground)
                                        .child("HyprDesk"),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(cx.theme().muted_foreground)
                                        .child("HYPRLAND CONTROL CENTER"),
                                ),
                        ),
                ),
            )
            .child(
                SidebarGroup::new("HOME").child(SidebarMenu::new().children([self.nav_item(
                    Page::Home,
                    "Home",
                    IconName::LayoutDashboard,
                    cx,
                )])),
            )
            .child(
                SidebarGroup::new("CONTROL CENTER").child(SidebarMenu::new().children([
                    self.nav_item(
                        Page::ControlCenter,
                        "Control Center",
                        IconName::LayoutDashboard,
                        cx,
                    ),
                    self.nav_item(Page::Launcher, "App Launcher", IconName::Folder, cx),
                    self.nav_item(Page::Network, "Network Studio", IconName::Settings, cx),
                    self.nav_item(
                        Page::Sound,
                        "Audio & Microphone Studio",
                        IconName::Settings,
                        cx,
                    ),
                    self.nav_item(Page::Bluetooth, "Bluetooth Studio", IconName::Settings, cx),
                    self.nav_item(Page::Display, "Display & Focus", IconName::Settings, cx),
                ])),
            )
            .child(
                SidebarGroup::new("DESIGN").child(SidebarMenu::new().children([
                    self.nav_item(Page::ThemeStudio, "Theme Studio", IconName::Settings, cx),
                    self.nav_item(Page::Windows, "Window Manager", IconName::Folder, cx),
                    self.nav_item(
                        Page::WindowRules,
                        "Window Rules Studio",
                        IconName::Settings,
                        cx,
                    ),
                    self.nav_item(Page::Keybinds, "Keybind Studio", IconName::Inbox, cx),
                    self.nav_item(
                        Page::Workspaces,
                        "Workspace Manager",
                        IconName::Calendar,
                        cx,
                    ),
                    self.nav_item(
                        Page::LayoutStudio,
                        "Layout Studio",
                        IconName::LayoutDashboard,
                        cx,
                    ),
                    self.nav_item(
                        Page::AnimationStudio,
                        "Animation Studio",
                        IconName::Settings,
                        cx,
                    ),
                    self.nav_item(
                        Page::Appearance,
                        "Appearance Studio",
                        IconName::Settings,
                        cx,
                    ),
                    self.nav_item(
                        Page::InputDevices,
                        "Input Devices Studio",
                        IconName::Settings,
                        cx,
                    ),
                ])),
            )
            .child(
                SidebarGroup::new("CONFIGURATION").child(SidebarMenu::new().children([
                    self.nav_item(Page::ConfigEditor, "Config Studio", IconName::Inbox, cx),
                    self.nav_item(
                        Page::Integration,
                        "Hyprland Integration Engine",
                        IconName::Settings,
                        cx,
                    ),
                    self.nav_item(Page::Profiles, "Desktop Profiles", IconName::Folder, cx),
                    self.nav_item(
                        Page::BackupRestore,
                        "Backup & Restore",
                        IconName::Folder,
                        cx,
                    ),
                    self.nav_item(Page::Diagnostics, "Diagnostics", IconName::Settings, cx),
                    self.nav_item(
                        Page::Activity,
                        "System Activity Center",
                        IconName::LayoutDashboard,
                        cx,
                    ),
                    self.nav_item(Page::Settings, "Settings", IconName::Settings, cx),
                    self.nav_item(Page::About, "About", IconName::Settings, cx),
                ])),
            )
            .footer(
                SidebarFooter::new().child(
                    v_flex()
                        .gap_1()
                        .child(
                            div()
                                .text_xs()
                                .font_weight(FontWeight::BOLD)
                                .text_color(cx.theme().muted_foreground)
                                .child("SESSION"),
                        )
                        .child(div().text_sm().text_color(cx.theme().foreground).child(
                            if self.snapshot.connected {
                                "Hyprland · Connected"
                            } else {
                                "Hyprland · Waiting"
                            },
                        ))
                        .child(
                            div()
                                .text_xs()
                                .text_color(cx.theme().muted_foreground)
                                .child("Noctalia shell integration"),
                        ),
                ),
            )
    }

    fn set_theme(&mut self, light: bool, cx: &mut Context<Self>) {
        self.light_theme = light;
        self.activity_log.push(format!(
            "Appearance changed · {}",
            if light { "Light" } else { "Dark" }
        ));
        let excess = self.activity_log.len().saturating_sub(8);
        if excess > 0 {
            self.activity_log.drain(..excess);
        }
        Theme::change(
            if light {
                ThemeMode::Light
            } else {
                ThemeMode::Dark
            },
            None,
            cx,
        );
        cx.refresh_windows();
        self.preference_notice = match save_theme(light) {
            Ok(()) => format!("Saved {} appearance", if light { "light" } else { "dark" }),
            Err(error) => format!("Appearance changed; preference save failed: {error}"),
        };
        cx.notify();
    }

    fn refresh_now(&mut self, cx: &mut Context<Self>) {
        self.snapshot.status = "Refreshing Hyprland state…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let snapshot = cx
                .background_spawn(async move { read_live_snapshot() })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.snapshot = snapshot;
                cx.notify();
            });
        })
        .detach();
    }

    fn open_page_window(&self, page: Page, title: String, cx: &mut Context<Self>) {
        let light_theme = self.light_theme;
        let options = WindowOptions {
            window_bounds: Some(WindowBounds::centered(None, size(px(1050.), px(760.)), cx)),
            titlebar: None,
            window_decorations: Some(WindowDecorations::Client),
            window_min_size: Some(size(px(720.), px(520.))),
            ..Default::default()
        };
        gpui_kit::open_window(options, cx, move |window, cx| {
            window.activate_window();
            window.set_window_title(&title);
            cx.new(move |cx| {
                let mut view = HyprDesk::new(window, cx, light_theme);
                view.page = page;
                view.standalone_page = true;
                view
            })
        })
        .detach_and_log_err(cx);
    }

    fn render_home(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let workspace_count = self
            .snapshot
            .workspaces
            .map(|v| v.to_string())
            .unwrap_or_else(|| "—".to_owned());
        let window_count = self
            .snapshot
            .windows
            .map(|v| v.to_string())
            .unwrap_or_else(|| "—".to_owned());
        let card =
            |title: &'static str, subtitle: &'static str, basis: f32, content: gpui::AnyElement| {
                v_flex()
                    .flex_1()
                    .min_w_0()
                    .flex_basis(px(basis))
                    .gap_3()
                    .p_4()
                    .rounded(px(24.))
                    .bg(cx.theme().popover)
                    .border_1()
                    .border_color(cx.theme().border)
                    .child(
                        h_flex()
                            .items_center()
                            .justify_between()
                            .child(
                                div()
                                    .text_lg()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(cx.theme().foreground)
                                    .child(title),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(cx.theme().muted_foreground)
                                    .child(subtitle),
                            ),
                    )
                    .child(content)
            };
        let wifi_button = if self.wifi_radio == "Enabled" {
            Button::new("home-wifi").primary()
        } else {
            Button::new("home-wifi").ghost()
        };
        let bluetooth_button = if self.bluetooth_powered == "Powered on" {
            Button::new("home-bluetooth").secondary()
        } else {
            Button::new("home-bluetooth").ghost()
        };
        let focus_is_on = self.dnd_enabled.to_lowercase().contains("enabled");
        let focus_button = if focus_is_on {
            Button::new("home-focus-toggle").primary()
        } else {
            Button::new("home-focus-toggle").ghost()
        };

        let control_center = card(
            "Control Center",
            "Quick system controls",
            340.,
            v_flex()
                .gap_3()
                .child(
                    h_flex()
                        .gap_2()
                        .child(
                            wifi_button
                                .label(format!("Wi-Fi · {}", self.wifi_radio))
                                .on_click(cx.listener(|view, _, _, cx| {
                                    let enabled = view.wifi_radio != "Enabled";
                                    view.change_wifi_radio(enabled, cx);
                                })),
                        )
                        .child(
                            bluetooth_button
                                .label(format!("Bluetooth · {}", self.bluetooth_powered))
                                .on_click(cx.listener(|view, _, _, cx| {
                                    let enabled = view.bluetooth_powered != "Powered on";
                                    view.change_bluetooth_power(enabled, cx);
                                })),
                        )
                        .into_any_element(),
                )
                .child(
                    h_flex()
                        .gap_2()
                        .child(
                            focus_button
                                .label(format!(
                                    "Focus · {}",
                                    if focus_is_on { "On" } else { "Off" }
                                ))
                                .on_click(cx.listener(|view, _, _, cx| {
                                    let enabled =
                                        !view.dnd_enabled.to_lowercase().contains("enabled");
                                    view.set_dnd(enabled, cx);
                                })),
                        )
                        .child(
                            Button::new("home-nightlight")
                                .ghost()
                                .label("Night light · Unavailable")
                                .disabled(true),
                        )
                        .child(
                            Button::new("home-microphone")
                                .ghost()
                                .label(format!("Microphone · {}", self.microphone_muted))
                                .disabled(
                                    self.microphone_muted == "—"
                                        || self.microphone_muted.starts_with("Unavailable"),
                                )
                                .on_click(cx.listener(|view, _, _, cx| {
                                    let muted = view.microphone_muted != "Muted";
                                    view.change_microphone_mute(muted, cx);
                                })),
                        )
                        .into_any_element(),
                )
                .child(
                    v_flex()
                        .gap_3()
                        .p_3()
                        .rounded(px(16.))
                        .bg(cx.theme().background)
                        .child(
                            div()
                                .text_sm()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(cx.theme().foreground)
                                .child("Volume & brightness"),
                        )
                        .child(
                            h_flex()
                                .items_center()
                                .gap_2()
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(cx.theme().muted_foreground)
                                        .child("Volume"),
                                )
                                .child(
                                    Slider::new(&self.audio_slider)
                                        .flex_1()
                                        .text_color(cx.theme().primary)
                                        .disabled(self.audio_volume == "—"),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(cx.theme().foreground)
                                        .child(self.audio_volume.clone()),
                                )
                                .into_any_element(),
                        )
                        .when(self.brightness_percent != "—", |panel| {
                            panel.child(
                                h_flex()
                                    .items_center()
                                    .gap_2()
                                    .child(
                                        div()
                                            .text_xs()
                                            .text_color(cx.theme().muted_foreground)
                                            .child("Brightness"),
                                    )
                                    .child(
                                        Slider::new(&self.brightness_slider)
                                            .flex_1()
                                            .text_color(cx.theme().primary),
                                    )
                                    .child(
                                        div()
                                            .text_xs()
                                            .text_color(cx.theme().foreground)
                                            .child(self.brightness_percent.clone()),
                                    )
                                    .into_any_element(),
                            )
                        })
                        .child(
                            h_flex()
                                .gap_2()
                                .child(
                                    Button::new("home-sound-open")
                                        .ghost()
                                        .label("Sound controls →")
                                        .on_click(cx.listener(|view, _, _, cx| {
                                            view.page = Page::Sound;
                                            cx.notify();
                                        })),
                                )
                                .child(
                                    Button::new("home-display-open")
                                        .ghost()
                                        .label("Display controls →")
                                        .on_click(cx.listener(|view, _, _, cx| {
                                            view.page = Page::Display;
                                            cx.notify();
                                        })),
                                )
                                .into_any_element(),
                        )
                        .into_any_element(),
                )
                .child(
                    div()
                        .text_xs()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(cx.theme().muted_foreground)
                        .child("NOW PLAYING"),
                )
                .child(
                    div()
                        .text_sm()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(cx.theme().foreground)
                        .child(self.media_title.clone()),
                )
                .child(
                    div()
                        .text_xs()
                        .text_color(cx.theme().muted_foreground)
                        .child(format!("{} · {}", self.media_artist, self.media_album)),
                )
                .child(
                    div()
                        .text_xs()
                        .text_color(cx.theme().muted_foreground)
                        .child(format!("{} · {}", self.media_player, self.media_status)),
                )
                .child(
                    h_flex()
                        .gap_2()
                        .child(
                            Button::new("home-media-prev")
                                .ghost()
                                .label("Previous")
                                .on_click(
                                    cx.listener(|view, _, _, cx| view.media_action("previous", cx)),
                                ),
                        )
                        .child(
                            Button::new("home-media-toggle")
                                .ghost()
                                .label("Play / Pause")
                                .on_click(cx.listener(|view, _, _, cx| {
                                    view.media_action("play-pause", cx)
                                })),
                        )
                        .child(
                            Button::new("home-media-next")
                                .ghost()
                                .label("Next")
                                .on_click(
                                    cx.listener(|view, _, _, cx| view.media_action("next", cx)),
                                ),
                        )
                        .child(
                            Button::new("home-media-refresh")
                                .ghost()
                                .label("Refresh")
                                .on_click(cx.listener(|view, _, _, cx| view.refresh_media(cx))),
                        )
                        .into_any_element(),
                )
                .into_any_element(),
        )
        .into_any_element();

        let hero_art = if self.light_theme {
            r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 160"><defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#9cc8f8"/><stop offset="1" stop-color="#e5f2ff"/></linearGradient></defs><rect width="320" height="160" fill="url(#sky)"/><circle cx="250" cy="35" r="18" fill="#fff6c9"/><path d="M0 120L70 55 125 112 190 35 275 115 320 76V160H0Z" fill="#7d9cc4"/><path d="M115 120L190 35 255 112 220 95 190 61 160 98Z" fill="#f5fbff"/><path d="M0 140L80 90 150 135 225 70 320 132V160H0Z" fill="#587eac"/><path d="M180 112L225 70 274 110 248 98 225 84 207 100Z" fill="#dcecff"/></svg>"##
        } else {
            r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 160"><defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#171342"/><stop offset="1" stop-color="#5743a8"/></linearGradient></defs><rect width="320" height="160" fill="url(#sky)"/><circle cx="252" cy="32" r="15" fill="#d8d4ff"/><g fill="#e7e2ff" opacity=".65"><circle cx="40" cy="24" r="1.5"/><circle cx="95" cy="18" r="1"/><circle cx="170" cy="25" r="1.4"/><circle cx="292" cy="65" r="1"/></g><path d="M0 125L70 50 125 110 190 28 275 112 320 70V160H0Z" fill="#33276f"/><path d="M115 120L190 28 255 112 220 92 190 56 160 98Z" fill="#bcb4f6"/><path d="M0 140L80 86 150 132 225 65 320 130V160H0Z" fill="#201a55"/><path d="M180 112L225 65 274 110 248 98 225 80 207 100Z" fill="#9185e8"/></svg>"##
        };
        let hero = h_flex()
            .items_center()
            .justify_between()
            .gap_5()
            .p_6()
            .rounded(px(24.))
            .bg(cx.theme().popover)
            .border_1()
            .border_color(cx.theme().border)
            .child(
                v_flex()
                    .flex_1()
                    .gap_3()
                    .child(
                        div()
                            .text_xs()
                            .font_weight(FontWeight::BOLD)
                            .text_color(cx.theme().primary)
                            .child("HYPRLAND DESKTOP COMPANION"),
                    )
                    .child(
                        div()
                            .text_3xl()
                            .font_weight(FontWeight::BOLD)
                            .text_color(cx.theme().foreground)
                            .child(self.system_snapshot.greeting.clone()),
                    )
                    .child(
                        div()
                            .text_sm()
                            .text_color(cx.theme().muted_foreground)
                            .child(self.system_snapshot.local_date.clone()),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(cx.theme().muted_foreground)
                            .child(format!(
                                "Hyprland · {} uptime · {}",
                                self.system_snapshot.uptime, self.snapshot.status
                            )),
                    )
                    .child(
                        Button::new("home-quick-actions")
                            .primary()
                            .label("Quick Actions →")
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.page = Page::ControlCenter;
                                view.refresh_wifi(cx);
                                view.refresh_bluetooth(cx);
                                view.refresh_audio(cx);
                                view.refresh_media(cx);
                                view.refresh_brightness(cx);
                                view.refresh_dnd(cx);
                                cx.notify();
                            })),
                    )
                    .into_any_element(),
            )
            .child(
                div()
                    .w(px(300.))
                    .h(px(145.))
                    .rounded(px(18.))
                    .overflow_hidden()
                    .child(svg().data(hero_art.as_bytes()).size_full()),
            )
            .into_any_element();
        let theme_preview = v_flex()
            .gap_3()
            .p_4()
            .rounded(px(20.))
            .bg(cx.theme().popover)
            .border_1()
            .border_color(cx.theme().border)
            .child(
                h_flex()
                    .items_center()
                    .justify_between()
                    .child(
                        div()
                            .text_lg()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(cx.theme().foreground)
                            .child("Theme Preview"),
                    )
                    .child(
                        Button::new("home-theme-studio")
                            .ghost()
                            .label("View All →")
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.page = Page::Appearance;
                                cx.notify();
                            })),
                    ),
            )
            .child(
                h_flex().gap_3().children(
                    [
                        cx.theme().primary,
                        cx.theme().secondary,
                        cx.theme().accent,
                        cx.theme().success,
                        cx.theme().warning,
                    ]
                    .into_iter()
                    .map(|color| div().flex_1().h(px(54.)).rounded(px(12.)).bg(color)),
                ),
            )
            .child(
                div()
                    .text_xs()
                    .text_color(cx.theme().muted_foreground)
                    .child(format!(
                        "{} appearance · {}",
                        if self.light_theme { "Light" } else { "Dark" },
                        self.preference_notice
                    )),
            )
            .into_any_element();
        let system_status = v_flex()
            .gap_3()
            .p_4()
            .rounded(px(20.))
            .bg(cx.theme().popover)
            .border_1()
            .border_color(cx.theme().border)
            .child(
                div()
                    .text_lg()
                    .font_weight(FontWeight::SEMIBOLD)
                    .text_color(cx.theme().foreground)
                    .child("System Status"),
            )
            .child(
                h_flex()
                    .items_center()
                    .gap_2()
                    .child(
                        div()
                            .size(px(8.))
                            .rounded(px(4.))
                            .bg(if self.snapshot.connected {
                                cx.theme().success
                            } else {
                                cx.theme().warning
                            }),
                    )
                    .child(
                        div()
                            .text_sm()
                            .text_color(cx.theme().foreground)
                            .child(format!(
                                "Hyprland · {}",
                                if self.snapshot.connected {
                                    "Running"
                                } else {
                                    "Waiting"
                                }
                            )),
                    ),
            )
            .child(
                div()
                    .text_sm()
                    .text_color(cx.theme().muted_foreground)
                    .child(format!(
                        "Compositor {} · {} workspaces · {} windows",
                        self.snapshot.version, workspace_count, window_count
                    )),
            )
            .child(
                div()
                    .text_sm()
                    .text_color(cx.theme().muted_foreground)
                    .child(format!(
                        "Appearance · {}",
                        if self.light_theme { "Light" } else { "Dark" }
                    )),
            )
            .child(
                div()
                    .text_sm()
                    .text_color(cx.theme().muted_foreground)
                    .child(format!(
                        "Noctalia palette · {}",
                        if self.noctalia_palette == "—" {
                            "Not queried"
                        } else {
                            self.noctalia_palette.as_str()
                        }
                    )),
            )
            .child(
                div()
                    .text_xs()
                    .text_color(cx.theme().muted_foreground)
                    .child(self.system_snapshot.status.clone()),
            )
            .into_any_element();
        let session_activity = v_flex()
            .gap_3()
            .p_4()
            .rounded(px(20.))
            .bg(cx.theme().popover)
            .border_1()
            .border_color(cx.theme().border)
            .child(
                div()
                    .text_lg()
                    .font_weight(FontWeight::SEMIBOLD)
                    .text_color(cx.theme().foreground)
                    .child("Recent Activity"),
            )
            .children(self.activity_log.iter().rev().take(5).map(|event| {
                div()
                    .text_sm()
                    .text_color(cx.theme().foreground)
                    .child(format!("• {event}"))
            }))
            .into_any_element();
        let header = h_flex()
            .items_center()
            .justify_between()
            .gap_4()
            .child(
                v_flex()
                    .gap_1()
                    .child(
                        div()
                            .text_3xl()
                            .font_weight(FontWeight::BOLD)
                            .text_color(cx.theme().foreground)
                            .child(self.system_snapshot.greeting.clone()),
                    )
                    .child(
                        div()
                            .text_sm()
                            .text_color(cx.theme().muted_foreground)
                            .child(format!(
                                "{} · {} · uptime {}",
                                self.system_snapshot.local_date,
                                self.snapshot.status,
                                self.system_snapshot.uptime
                            )),
                    )
                    .into_any_element(),
            )
            .child(
                h_flex()
                    .items_center()
                    .gap_2()
                    .child(
                        div()
                            .px_3()
                            .py_2()
                            .rounded(px(12.))
                            .bg(cx.theme().background)
                            .text_xs()
                            .text_color(cx.theme().muted_foreground)
                            .child(format!(
                                "Updates · {}  |  Firewall · {}",
                                self.system_snapshot.updates_status,
                                self.system_snapshot.firewall_status
                            )),
                    )
                    .child(
                        Button::new("home-launcher")
                            .ghost()
                            .label("App Launcher")
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.open_page_window(
                                    Page::Launcher,
                                    "HyprDesk App Launcher".to_owned(),
                                    cx,
                                );
                            })),
                    )
                    .child(
                        Button::new("home-control-center-window")
                            .ghost()
                            .label("Control Center")
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.open_page_window(
                                    Page::ControlCenter,
                                    "HyprDesk Control Center".to_owned(),
                                    cx,
                                );
                            })),
                    )
                    .child(
                        Button::new("home-theme")
                            .ghost()
                            .label(if self.light_theme {
                                "Dark theme"
                            } else {
                                "Light theme"
                            })
                            .on_click(
                                cx.listener(|view, _, _, cx| view.set_theme(!view.light_theme, cx)),
                            ),
                    )
                    .child(
                        Button::new("home-refresh")
                            .ghost()
                            .label("Refresh")
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.refresh_now(cx);
                                view.refresh_wifi(cx);
                                view.refresh_bluetooth(cx);
                                view.refresh_audio(cx);
                                view.refresh_media(cx);
                                view.refresh_brightness(cx);
                                view.refresh_dnd(cx);
                                view.refresh_noctalia_theme(cx);
                            })),
                    )
                    .into_any_element(),
            )
            .into_any_element();

        v_flex()
            .size_full()
            .gap_4()
            .px_7()
            .py_6()
            .child(hero)
            .child(header)
            .child(
                h_flex()
                    .gap_4()
                    .items_stretch()
                    .flex_wrap()
                    .child(system_status)
                    .child(control_center)
                    .child(session_activity),
            )
            .child(theme_preview)
    }

    fn render_config_editor(&self, cx: &mut Context<Self>) -> impl IntoElement {
        v_flex()
            .size_full()
            .gap_3()
            .p_6()
            .child(
                h_flex()
                    .items_center()
                    .justify_between()
                    .child(
                        v_flex()
                            .gap_1()
                            .child(
                                div()
                                    .text_2xl()
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(cx.theme().foreground)
                                    .child("Config Editor"),
                            )
                            .child(
                                div()
                                    .text_sm()
                                    .text_color(cx.theme().muted_foreground)
                                    .child("Edit the active Hyprland Lua or hyprlang config. Apply is backup-first, reloads and verifies IPC, with rollback on failure."),
                            ),
                    )
                    .child(
                        Button::new("config-editor-apply")
                            .primary()
                            .label("Apply & Reload")
                            .disabled(!self.config_editor_loaded)
                            .on_click(cx.listener(|view, _, _, cx| view.apply_config_editor(cx))),
                    ),
            )
            .child(
                div()
                    .text_xs()
                    .text_color(cx.theme().muted_foreground)
                    .child(self.config_editor_status.clone()),
            )
            .child(
                Editor::new(&self.config_editor)
                    .h(px(580.))
                    .bordered(true),
            )
            .into_any_element()
    }

    fn apply_config_editor(&mut self, cx: &mut Context<Self>) {
        let content = self.config_editor.read(cx).value().to_string();
        let config_path = match ConfigFile::discover() {
            Ok(config) => config.path.to_string_lossy().into_owned(),
            Err(error) => {
                self.config_editor_status = format!("Apply refused · {error}");
                cx.notify();
                return;
            }
        };
        self.config_editor_status = "Validating, backing up and applying config…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { apply_config(&config_path, &content) })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.config_editor_status = match result {
                    Ok(report) if report.verified => format!(
                        "Applied and verified · automatic backup {}",
                        report.backup_path.display()
                    ),
                    Ok(_) => "Apply returned without post-reload IPC verification".to_owned(),
                    Err(error) => format!("Apply failed · {error}"),
                };
                cx.notify();
            });
        })
        .detach();
    }

    fn render_about(&self, cx: &mut Context<Self>) -> impl IntoElement {
        v_flex()
            .size_full()
            .gap_4()
            .p_6()
            .child(
                h_flex()
                    .items_center()
                    .gap_4()
                    .child(
                        div()
                            .size(px(72.))
                            .rounded(px(20.))
                            .bg(cx.theme().primary)
                            .text_color(cx.theme().primary_foreground)
                            .text_3xl()
                            .font_weight(FontWeight::BOLD)
                            .items_center()
                            .justify_center()
                            .child("H"),
                    )
                    .child(
                        v_flex()
                            .gap_1()
                            .child(
                                div()
                                    .text_2xl()
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(cx.theme().foreground)
                                    .child("HyprDesk"),
                            )
                            .child(
                                div()
                                    .text_sm()
                                    .text_color(cx.theme().muted_foreground)
                                    .child(format!("Version {} · Hyprland desktop companion", env!("CARGO_PKG_VERSION"))),
                            ),
                    ),
            )
            .child(info_panel(
                "Purpose",
                "A native Hyprland control center for live desktop state, quick system controls, workspace/window management, configuration profiles and safe restore workflows.",
                cx,
            ))
            .child(info_panel(
                "Runtime",
                "Rust · GPUI Kit · native Linux provider integrations · user-session scope",
                cx,
            ))
            .child(info_panel(
                "Safety model",
                "Provider-backed state only; configuration writes create backups, reload Hyprland and verify IPC before reporting success.",
                cx,
            ))
            .child(info_panel(
                "Current compositor",
                &format!("Hyprland {} · {}", self.snapshot.version, self.snapshot.status),
                cx,
            ))
            .into_any_element()
    }

    fn render_profiles(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let profiles = list_config_profiles();
        v_flex()
            .size_full()
            .gap_4()
            .p_6()
            .child(
                v_flex()
                    .gap_1()
                    .child(
                        div()
                            .text_2xl()
                            .font_weight(FontWeight::BOLD)
                            .text_color(cx.theme().foreground)
                            .child("Profiles"),
                    )
                    .child(
                        div()
                            .text_sm()
                            .text_color(cx.theme().muted_foreground)
                            .child("Save and apply named Hyprland configuration snapshots. Applying always backs up the active config, reloads and verifies IPC."),
                    ),
            )
            .child(
                h_flex()
                    .items_center()
                    .gap_2()
                    .p_3()
                    .rounded(px(12.))
                    .bg(cx.theme().popover)
                    .border_1()
                    .border_color(cx.theme().border)
                    .child(Input::new(&self.profile_name_input))
                    .child(
                        Button::new("profile-save-current")
                            .primary()
                            .label("Save Current Config")
                            .on_click(cx.listener(|view, _, _, cx| view.save_config_profile(cx))),
                    ),
            )
            .child(
                div()
                    .text_sm()
                    .text_color(cx.theme().muted_foreground)
                    .child(self.profile_status.clone()),
            )
            .child(
                v_flex()
                    .gap_2()
                    .child(
                        div()
                            .text_lg()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(cx.theme().foreground)
                            .child(format!("Saved Profiles · {}", profiles.len())),
                    )
                    .children(profiles.into_iter().map(|(name, path)| {
                        let apply_path = path.clone();
                        let delete_path = path.clone();
                        h_flex()
                            .items_center()
                            .justify_between()
                            .gap_3()
                            .p_3()
                            .rounded(px(12.))
                            .bg(cx.theme().popover)
                            .border_1()
                            .border_color(cx.theme().border)
                            .child(
                                div()
                                    .flex_1()
                                    .min_w_0()
                                    .text_sm()
                                    .text_color(cx.theme().foreground)
                                    .child(name),
                            )
                            .child(
                                Button::new(format!(
                                    "profile-apply-{}",
                                    path.file_name()
                                        .and_then(|value| value.to_str())
                                        .unwrap_or("profile")
                                ))
                                .primary()
                                .label("Apply")
                                .on_click(cx.listener(move |view, _, _, cx| {
                                    view.apply_config_profile(apply_path.clone(), cx)
                                })),
                            )
                            .child(
                                Button::new(format!(
                                    "profile-delete-{}",
                                    path.file_name()
                                        .and_then(|value| value.to_str())
                                        .unwrap_or("profile")
                                ))
                                .ghost()
                                .label("Delete")
                                .on_click(cx.listener(move |view, _, _, cx| {
                                    view.delete_config_profile(delete_path.clone(), cx)
                                })),
                            )
                    })),
            )
            .into_any_element()
    }

    fn save_config_profile(&mut self, cx: &mut Context<Self>) {
        let name = self.profile_name_input.read(cx).value().to_string();
        let safe_name = name.trim();
        if safe_name.is_empty()
            || !safe_name.chars().all(|character| {
                character.is_ascii_alphanumeric() || character == '-' || character == '_'
            })
        {
            self.profile_status =
                "Use a profile name containing only ASCII letters, digits, hyphens or underscores"
                    .to_owned();
            cx.notify();
            return;
        }
        let result = ConfigFile::discover()
            .map_err(|error| error.to_string())
            .and_then(|config| {
                let directory = std::env::var_os("HOME")
                    .map(PathBuf::from)
                    .ok_or_else(|| "HOME is unavailable".to_owned())?
                    .join(".config/hyprdesk/profiles");
                fs::create_dir_all(&directory).map_err(|error| error.to_string())?;
                let target = directory.join(format!("{safe_name}.profile"));
                if target.exists() {
                    return Err("A profile with this name already exists".to_owned());
                }
                fs::write(&target, config.content).map_err(|error| error.to_string())?;
                Ok(target)
            });
        self.profile_status = match result {
            Ok(path) => format!("Profile saved · {}", path.display()),
            Err(error) => format!("Profile save failed · {error}"),
        };
        cx.notify();
    }

    fn apply_config_profile(&mut self, profile: PathBuf, cx: &mut Context<Self>) {
        if !list_config_profiles()
            .iter()
            .any(|(_, path)| path == &profile)
        {
            self.profile_status =
                "Apply refused · profile is not in the discovered profile list".to_owned();
            cx.notify();
            return;
        }
        self.profile_status = format!("Applying profile {}…", profile.display());
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move {
                    let config = ConfigFile::discover().map_err(|error| error.to_string())?;
                    let content =
                        fs::read_to_string(&profile).map_err(|error| error.to_string())?;
                    let path = config.path.to_string_lossy().into_owned();
                    apply_config(&path, &content).map_err(|error| error.to_string())
                })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.profile_status = match result {
                    Ok(report) if report.verified => format!(
                        "Profile applied and verified · rollback backup {}",
                        report.backup_path.display()
                    ),
                    Ok(_) => "Profile reload returned without IPC verification".to_owned(),
                    Err(error) => format!("Profile apply failed · {error}"),
                };
                cx.notify();
            });
        })
        .detach();
    }

    fn delete_config_profile(&mut self, profile: PathBuf, cx: &mut Context<Self>) {
        if !list_config_profiles()
            .iter()
            .any(|(_, path)| path == &profile)
        {
            self.profile_status =
                "Delete refused · profile is not in the discovered profile list".to_owned();
            cx.notify();
            return;
        }
        self.profile_status = match fs::remove_file(&profile) {
            Ok(()) => format!("Profile deleted · {}", profile.display()),
            Err(error) => format!("Profile deletion failed · {error}"),
        };
        cx.notify();
    }

    fn render_diagnostics(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let config_status = ConfigFile::discover()
            .and_then(|config| {
                config.validate_syntax()?;
                Ok(format!(
                    "Readable · syntax preflight passed · {}",
                    config.path.display()
                ))
            })
            .unwrap_or_else(|error| format!("Unavailable / invalid · {error}"));
        v_flex()
            .size_full()
            .gap_4()
            .p_6()
            .child(
                v_flex()
                    .gap_1()
                    .child(
                        div()
                            .text_2xl()
                            .font_weight(FontWeight::BOLD)
                            .text_color(cx.theme().foreground)
                            .child("Diagnostics"),
                    )
                    .child(
                        div()
                            .text_sm()
                            .text_color(cx.theme().muted_foreground)
                            .child("Live provider discovery and session health. Missing providers are reported, never replaced with demo values."),
                    ),
            )
            .child(
                h_flex()
                    .gap_3()
                    .flex_wrap()
                    .child(metric_card(
                        "HYPRLAND IPC",
                        (if self.snapshot.connected { "Connected" } else { "Unavailable" }).to_owned(),
                        "Live compositor snapshot",
                        cx,
                    ))
                    .child(metric_card(
                        "SYSTEM TELEMETRY",
                        self.system_snapshot.status.clone(),
                        "Host / procfs provider",
                        cx,
                    ))
                    .child(metric_card(
                        "CONFIG PREFLIGHT",
                        (if config_status.starts_with("Readable") {
                            "Passed"
                        } else {
                            "Unavailable"
                        })
                        .to_owned(),
                        "Read-only check · no config writes",
                        cx,
                    )),
            )
            .child(info_panel("Detected provider CLIs", &provider_diagnostics(), cx))
            .child(info_panel("Hyprland IPC details", &self.snapshot.status, cx))
            .child(info_panel("NetworkManager", &self.wifi_status, cx))
            .child(info_panel("BlueZ", &self.bluetooth_status, cx))
            .child(info_panel("PipeWire", &self.audio_status, cx))
            .child(info_panel("Noctalia IPC", &self.noctalia_status, cx))
            .child(info_panel("Hyprland config", &config_status, cx))
            .into_any_element()
    }

    fn render_backup_restore(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let config_path = ConfigFile::discover()
            .map(|config| config.path.display().to_string())
            .unwrap_or_else(|error| format!("Unavailable · {error}"));
        let backups = list_config_backups();
        v_flex()
            .size_full()
            .gap_4()
            .p_6()
            .child(
                v_flex()
                    .gap_1()
                    .child(
                        div()
                            .text_2xl()
                            .font_weight(FontWeight::BOLD)
                            .text_color(cx.theme().foreground)
                            .child("Backup & Restore"),
                    )
                    .child(
                        div()
                            .text_sm()
                            .text_color(cx.theme().muted_foreground)
                            .child("Create a recoverable copy of your Hyprland config. Restore creates a fresh rollback copy, reloads Hyprland and verifies IPC."),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(cx.theme().muted_foreground)
                            .child(format!("Current config · {config_path}")),
                    ),
            )
            .child(
                h_flex()
                    .items_center()
                    .justify_between()
                    .gap_3()
                    .p_4()
                    .rounded(px(16.))
                    .bg(cx.theme().popover)
                    .border_1()
                    .border_color(cx.theme().border)
                    .child(
                        div()
                            .flex_1()
                            .text_sm()
                            .text_color(cx.theme().foreground)
                            .child(self.backup_status.clone()),
                    )
                    .child(
                        Button::new("config-create-backup")
                            .primary()
                            .label("Create Backup")
                            .on_click(cx.listener(|view, _, _, cx| view.create_config_backup(cx))),
                    ),
            )
            .child(
                v_flex()
                    .gap_2()
                    .child(
                        div()
                            .text_lg()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(cx.theme().foreground)
                            .child(format!("Available Backups · {}", backups.len())),
                    )
                    .children(backups.into_iter().map(|(name, path)| {
                        let restore_path = path.clone();
                        h_flex()
                            .items_center()
                            .justify_between()
                            .gap_3()
                            .p_3()
                            .rounded(px(12.))
                            .bg(cx.theme().popover)
                            .border_1()
                            .border_color(cx.theme().border)
                            .child(
                                div()
                                    .flex_1()
                                    .min_w_0()
                                    .text_sm()
                                    .text_color(cx.theme().foreground)
                                    .child(name),
                            )
                            .child(
                                Button::new(format!(
                                    "config-restore-{}",
                                    path.file_name()
                                        .and_then(|value| value.to_str())
                                        .unwrap_or("backup")
                                ))
                                .ghost()
                                .label("Restore")
                                .on_click(cx.listener(move |view, _, _, cx| {
                                    view.restore_config_backup(restore_path.clone(), cx)
                                })),
                            )
                    })),
            )
            .into_any_element()
    }

    fn create_config_backup(&mut self, cx: &mut Context<Self>) {
        let result = ConfigFile::discover()
            .map_err(|error| error.to_string())
            .and_then(|config| {
                let directory = std::env::var_os("HOME")
                    .map(PathBuf::from)
                    .ok_or_else(|| "HOME is unavailable".to_owned())?
                    .join(".config/hyprdesk/backups");
                fs::create_dir_all(&directory).map_err(|error| error.to_string())?;
                let stamp = SystemTime::now()
                    .duration_since(UNIX_EPOCH)
                    .unwrap_or_default()
                    .as_nanos();
                let target = directory.join(format!("hyprdesk-config-{stamp}.backup"));
                fs::copy(&config.path, &target).map_err(|error| error.to_string())?;
                Ok(target)
            });
        self.backup_status = match result {
            Ok(path) => format!("Backup created · {}", path.display()),
            Err(error) => format!("Backup failed · {error}"),
        };
        cx.notify();
    }

    fn restore_config_backup(&mut self, backup: PathBuf, cx: &mut Context<Self>) {
        if !list_config_backups()
            .iter()
            .any(|(_, path)| path == &backup)
        {
            self.backup_status =
                "Restore refused · file is not in the discovered backup list".to_owned();
            cx.notify();
            return;
        }
        self.backup_status = format!("Validating and restoring {}…", backup.display());
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move {
                    let config = ConfigFile::discover().map_err(|error| error.to_string())?;
                    let content = fs::read_to_string(&backup).map_err(|error| error.to_string())?;
                    let path = config.path.to_string_lossy().into_owned();
                    apply_config(&path, &content).map_err(|error| error.to_string())
                })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.backup_status = match result {
                    Ok(report) if report.verified => format!(
                        "Restored and verified · automatic rollback backup {}",
                        report.backup_path.display()
                    ),
                    Ok(_) => "Restore returned without post-reload verification".to_owned(),
                    Err(error) => format!("Restore failed · {error}"),
                };
                cx.notify();
            });
        })
        .detach();
    }

    fn render_launcher(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let query = self.launcher_search.read(cx).value().to_lowercase();
        let selected_category = self.launcher_category.clone();
        let category_key = match selected_category.as_str() {
            "Internet" => "Network",
            "Multimedia" => "AudioVideo",
            "Development" => "Development",
            "Office" => "Office",
            "Graphics" => "Graphics",
            "Utilities" => "Utility",
            _ => "",
        };
        let known_categories = [
            "Network",
            "AudioVideo",
            "Development",
            "Office",
            "Graphics",
            "Utility",
        ];
        let all_entries = self.launcher_entries.clone();
        let entries = all_entries
            .iter()
            .cloned()
            .filter(|(name, _, categories)| {
                let matches_query = name.to_lowercase().contains(&query);
                let matches_category = match selected_category.as_str() {
                    "All Apps" => true,
                    "Others" => !categories
                        .iter()
                        .any(|category| known_categories.contains(&category.as_str())),
                    _ => categories
                        .iter()
                        .any(|category| category.as_str() == category_key),
                };
                matches_query && matches_category
            })
            .collect::<Vec<_>>();
        let categories = [
            "All Apps",
            "Internet",
            "Multimedia",
            "Development",
            "Office",
            "Graphics",
            "Utilities",
            "Others",
        ];
        let category_buttons = categories.into_iter().map(|category| {
            let category = category.to_owned();
            let button = if self.launcher_category == category {
                Button::new(format!("launcher-category-{category}")).primary()
            } else {
                Button::new(format!("launcher-category-{category}")).ghost()
            };
            button
                .label(category.clone())
                .on_click(cx.listener(move |view, _, _, cx| {
                    view.launcher_category = category.clone();
                    cx.notify();
                }))
        });
        let entry_count = entries.len();
        let app_rows = entries.into_iter().map(|(name, path, _categories)| {
            let launch_path = path.clone();
            let favorite_name = name.clone();
            let is_favorite = self.launcher_favorites.contains(&name);
            h_flex()
                .items_center()
                .justify_between()
                .gap_3()
                .p_3()
                .rounded(px(12.))
                .bg(cx.theme().popover)
                .border_1()
                .border_color(cx.theme().border)
                .child(
                    div()
                        .flex_1()
                        .min_w_0()
                        .text_sm()
                        .font_weight(FontWeight::SEMIBOLD)
                        .text_color(cx.theme().foreground)
                        .child(name),
                )
                .child(
                    Button::new(format!(
                        "launch-{}",
                        path.file_name()
                            .and_then(|value| value.to_str())
                            .unwrap_or("entry")
                    ))
                    .primary()
                    .label("Launch")
                    .on_click(cx.listener(move |view, _, _, cx| {
                        view.launch_desktop_entry(launch_path.clone(), cx)
                    })),
                )
                .child(
                    Button::new(format!(
                        "favorite-{}",
                        path.file_name()
                            .and_then(|value| value.to_str())
                            .unwrap_or("entry")
                    ))
                    .ghost()
                    .label(if is_favorite { "★" } else { "☆" })
                    .on_click(cx.listener(move |view, _, _, cx| {
                        view.toggle_launcher_favorite(favorite_name.clone(), cx)
                    })),
                )
        });
        let favorite_rows = all_entries
            .into_iter()
            .filter(|(name, _, _)| self.launcher_favorites.contains(name))
            .map(|(name, path, _)| {
                let launch_path = path.clone();
                h_flex()
                    .items_center()
                    .justify_between()
                    .gap_2()
                    .child(
                        div()
                            .flex_1()
                            .min_w_0()
                            .text_xs()
                            .text_color(cx.theme().foreground)
                            .child(name),
                    )
                    .child(
                        Button::new(format!(
                            "favorite-launch-{}",
                            path.file_name()
                                .and_then(|value| value.to_str())
                                .unwrap_or("entry")
                        ))
                        .ghost()
                        .label("Launch")
                        .on_click(cx.listener(move |view, _, _, cx| {
                            view.launch_desktop_entry(launch_path.clone(), cx)
                        })),
                    )
            });
        v_flex()
            .size_full()
            .gap_4()
            .p_6()
            .child(
                v_flex()
                    .gap_1()
                    .child(
                        div()
                            .text_2xl()
                            .font_weight(FontWeight::BOLD)
                            .text_color(cx.theme().foreground)
                            .child("App Launcher"),
                    )
                    .child(
                        div()
                            .text_sm()
                            .text_color(cx.theme().muted_foreground)
                            .child(
                                "Launch installed applications from native desktop-entry files.",
                            ),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(cx.theme().muted_foreground)
                            .child(format!(
                                "{} matching applications · {}",
                                entry_count, self.preference_notice
                            )),
                    ),
            )
            .child(
                h_flex()
                    .items_center()
                    .gap_2()
                    .p_3()
                    .rounded(px(12.))
                    .bg(cx.theme().popover)
                    .border_1()
                    .border_color(cx.theme().border)
                    .child(Input::new(&self.launcher_search)),
            )
            .child(
                h_flex()
                    .gap_4()
                    .child(v_flex().w(px(170.)).gap_1().children(category_buttons))
                    .child(
                        v_flex()
                            .flex_1()
                            .gap_2()
                            .overflow_y_scrollbar()
                            .children(app_rows),
                    )
                    .child(
                        v_flex()
                            .w(px(180.))
                            .gap_2()
                            .child(
                                div()
                                    .text_sm()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(cx.theme().foreground)
                                    .child("Favorites"),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(cx.theme().muted_foreground)
                                    .child(if self.launcher_favorites.is_empty() {
                                        "No favorites yet · use ☆ to pin"
                                    } else {
                                        "Pinned applications"
                                    }),
                            )
                            .children(favorite_rows),
                    ),
            )
            .into_any_element()
    }

    fn render_appearance_settings(&self, cx: &mut Context<Self>) -> impl IntoElement {
        v_flex()
            .size_full()
            .gap_4()
            .p_6()
            .child(
                v_flex()
                    .gap_1()
                    .child(
                        div()
                            .text_2xl()
                            .font_weight(FontWeight::BOLD)
                            .text_color(cx.theme().foreground)
                            .child("Appearance"),
                    )
                    .child(
                        div()
                            .text_sm()
                            .text_color(cx.theme().muted_foreground)
                            .child("Choose HyprDesk's application theme. Theme Studio separately previews and reads Noctalia palette information."),
                    ),
            )
            .child(
                h_flex()
                    .gap_3()
                    .child(
                        Button::new("appearance-light")
                            .primary()
                            .label(if self.light_theme { "Light · Active" } else { "Switch to Light" })
                            .on_click(cx.listener(|view, _, _, cx| view.set_theme(true, cx))),
                    )
                    .child(
                        Button::new("appearance-dark")
                            .primary()
                            .label(if !self.light_theme { "Dark · Active" } else { "Switch to Dark" })
                            .on_click(cx.listener(|view, _, _, cx| view.set_theme(false, cx))),
                    ),
            )
            .child(
                h_flex()
                    .gap_3()
                    .children([
                        cx.theme().background,
                        cx.theme().popover,
                        cx.theme().primary,
                        cx.theme().secondary,
                        cx.theme().accent,
                    ]
                    .into_iter()
                    .map(|color| {
                        div()
                            .flex_1()
                            .h(px(80.))
                            .rounded(px(16.))
                            .bg(color)
                    })),
            )
            .child(info_panel(
                "Current appearance",
                if self.light_theme { "Light theme is active" } else { "Dark theme is active" },
                cx,
            ))
            .into_any_element()
    }

    fn render_layout_studio(&self, cx: &mut Context<Self>) -> impl IntoElement {
        v_flex()
            .size_full()
            .gap_4()
            .p_6()
            .child(
                v_flex()
                    .gap_1()
                    .child(
                        div()
                            .text_2xl()
                            .font_weight(FontWeight::BOLD)
                            .text_color(cx.theme().foreground)
                            .child("Layout Studio"),
                    )
                    .child(
                        div()
                            .text_sm()
                            .text_color(cx.theme().muted_foreground)
                            .child("Switch Hyprland's built-in Master or Dwindle layout at runtime and verify the compositor read-back."),
                    ),
            )
            .child(
                h_flex()
                    .items_center()
                    .justify_between()
                    .gap_3()
                    .p_4()
                    .rounded(px(16.))
                    .bg(cx.theme().popover)
                    .border_1()
                    .border_color(cx.theme().border)
                    .child(
                        div()
                            .flex_1()
                            .text_sm()
                            .text_color(cx.theme().foreground)
                            .child(self.layout_status.clone()),
                    )
                    .child(
                        Button::new("layout-refresh")
                            .ghost()
                            .label("Read Current")
                            .on_click(cx.listener(|view, _, _, cx| view.refresh_runtime_layout(cx))),
                    ),
            )
            .child(
                h_flex()
                    .gap_3()
                    .child(
                        Button::new("layout-dwindle")
                            .primary()
                            .label("Dwindle")
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.set_runtime_layout("dwindle".to_owned(), cx)
                            })),
                    )
                    .child(
                        Button::new("layout-master")
                            .primary()
                            .label("Master")
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.set_runtime_layout("master".to_owned(), cx)
                            })),
                    ),
            )
            .child(info_panel(
                "Live desktop inventory",
                &format!(
                    "{} workspaces · {} windows · {}",
                    self.snapshot.workspaces.unwrap_or(0),
                    self.snapshot.windows.unwrap_or(0),
                    self.snapshot.status
                ),
                cx,
            ))
            .child(info_panel(
                "Persistence",
                "This switch is runtime-only. Save the general:layout setting in your Hyprland config or a profile to persist it across sessions.",
                cx,
            ))
            .into_any_element()
    }

    fn refresh_runtime_layout(&mut self, cx: &mut Context<Self>) {
        self.layout_status = "Reading general:layout from Hyprland IPC…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { read_runtime_layout() })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.layout_status = result
                    .map(|layout| format!("Current layout · {layout}"))
                    .unwrap_or_else(|error| format!("Layout query failed · {error}"));
                cx.notify();
            });
        })
        .detach();
    }

    fn set_runtime_layout(&mut self, layout: String, cx: &mut Context<Self>) {
        self.layout_status = format!("Switching to {layout}…");
        cx.notify();
        let layout_for_call = layout.clone();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { set_runtime_layout(&layout_for_call) })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.layout_status = result
                    .map(|current| format!("Layout changed and verified · {current}"))
                    .unwrap_or_else(|error| format!("Layout switch failed · {error}"));
                cx.notify();
            });
        })
        .detach();
    }

    fn render_animation_studio(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let options = [
            (
                "animations:enabled",
                "Animations",
                "Hyprland window and workspace animations",
            ),
            (
                "decoration:blur:enabled",
                "Blur",
                "Window and layer blur effects",
            ),
            (
                "decoration:shadow:enabled",
                "Shadows",
                "Window shadow rendering",
            ),
            (
                "misc:vfr",
                "Variable Frame Rate",
                "Reduce redraws when the desktop is idle",
            ),
        ];
        v_flex()
            .size_full()
            .gap_4()
            .p_6()
            .child(
                v_flex()
                    .gap_1()
                    .child(
                        div()
                            .text_2xl()
                            .font_weight(FontWeight::BOLD)
                            .text_color(cx.theme().foreground)
                            .child("Animation Studio"),
                    )
                    .child(
                        div()
                            .text_sm()
                            .text_color(cx.theme().muted_foreground)
                            .child("These actions use Hyprland's allowlisted runtime keyword API. Changes are temporary until saved to your config."),
                    ),
            )
            .child(
                div()
                    .text_sm()
                    .text_color(cx.theme().muted_foreground)
                    .child(self.runtime_option_status.clone()),
            )
            .children(options.into_iter().map(|(option, title, description)| {
                let enable_option = option.to_owned();
                let disable_option = option.to_owned();
                v_flex()
                    .gap_2()
                    .p_4()
                    .rounded(px(16.))
                    .bg(cx.theme().popover)
                    .border_1()
                    .border_color(cx.theme().border)
                    .child(
                        div()
                            .text_lg()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(cx.theme().foreground)
                            .child(title),
                    )
                    .child(
                        div()
                            .text_sm()
                            .text_color(cx.theme().muted_foreground)
                            .child(description),
                    )
                    .child(
                        h_flex()
                            .gap_2()
                            .child(
                                Button::new(format!("animation-enable-{option}"))
                                    .primary()
                                    .label("Enable")
                                    .on_click(cx.listener(move |view, _, _, cx| {
                                        view.set_runtime_option(enable_option.clone(), true, cx)
                                    })),
                            )
                            .child(
                                Button::new(format!("animation-disable-{option}"))
                                    .ghost()
                                    .label("Disable")
                                    .on_click(cx.listener(move |view, _, _, cx| {
                                        view.set_runtime_option(disable_option.clone(), false, cx)
                                    })),
                            ),
                    )
            }))
            .into_any_element()
    }

    fn set_runtime_option(&mut self, option: String, enabled: bool, cx: &mut Context<Self>) {
        self.runtime_option_status = format!("Applying {option} = {enabled}…");
        cx.notify();
        let option_for_call = option.clone();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { set_runtime_bool_option(&option_for_call, enabled) })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.runtime_option_status = match result {
                    Ok(_) => format!("Applied {option} = {enabled} through Hyprland IPC"),
                    Err(error) => format!("Runtime option failed · {error}"),
                };
                cx.notify();
            });
        })
        .detach();
    }

    fn render_appearance(&self, cx: &mut Context<Self>) -> impl IntoElement {
        v_flex()
            .size_full()
            .gap_5()
            .p_6()
            .child(
                v_flex()
                    .gap_1()
                    .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Theme Studio"))
                    .child(div().text_sm().text_color(cx.theme().muted_foreground).child("Choose the appearance for the complete application.")),
            )
            .child(
                h_flex()
                    .gap_3()
                    .child(
                        v_flex()
                            .flex_1()
                            .gap_3()
                            .p_5()
                            .rounded(px(16.))
                            .bg(cx.theme().popover)
                            .border_1()
                            .border_color(cx.theme().border)
                            .child(div().text_lg().font_weight(FontWeight::SEMIBOLD).text_color(cx.theme().foreground).child("Dark appearance"))
                            .child(div().text_sm().text_color(cx.theme().muted_foreground).child("Deep surfaces with restrained accents and high-contrast text."))
                            .child(
                                Button::new("use-dark-theme")
                                    .primary()
                                    .label(if self.light_theme { "Use dark" } else { "Current theme" })
                                    .on_click(cx.listener(|view, _, _, cx| view.set_theme(false, cx))),
                            ),
                    )
                    .child(
                        v_flex()
                            .flex_1()
                            .gap_3()
                            .p_5()
                            .rounded(px(16.))
                            .bg(cx.theme().popover)
                            .border_1()
                            .border_color(cx.theme().border)
                            .child(div().text_lg().font_weight(FontWeight::SEMIBOLD).text_color(cx.theme().foreground).child("Light appearance"))
                            .child(div().text_sm().text_color(cx.theme().muted_foreground).child("Bright surfaces with clear separators and readable secondary text."))
                            .child(
                                Button::new("use-light-theme")
                                    .primary()
                                    .label(if self.light_theme { "Current theme" } else { "Use light" })
                                    .on_click(cx.listener(|view, _, _, cx| view.set_theme(true, cx))),
                            ),
                    ),
            )
            .child(info_panel("Preference storage", "The selected mode is stored in the HyprDesk user configuration directory.", cx))
            .child(div().text_xs().text_color(cx.theme().muted_foreground).child(self.preference_notice.clone()))
    }

    fn refresh_wifi(&mut self, cx: &mut Context<Self>) {
        self.wifi_status = "Querying NetworkManager…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { (read_wifi_snapshot(), read_saved_connections()) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    (Ok(snapshot), profiles) => {
                        view.wifi_scan = snapshot.networks.clone();
                        view.wifi_radio = if snapshot.radio_enabled {
                            "Enabled".to_owned()
                        } else {
                            "Disabled".to_owned()
                        };
                        view.wifi_networks = if snapshot.networks.is_empty() {
                            "No visible networks (or radio disabled)".to_owned()
                        } else {
                            snapshot
                                .networks
                                .iter()
                                .map(|network| {
                                    format!(
                                        "{}{} · {} · {}",
                                        if network.in_use { "Connected: " } else { "" },
                                        network.ssid,
                                        network
                                            .signal_percent
                                            .map(|value| format!("{value}%"))
                                            .unwrap_or_else(|| "signal n/a".to_owned()),
                                        if network.security.is_empty() {
                                            "Open/unknown security"
                                        } else {
                                            &network.security
                                        }
                                    )
                                })
                                .collect::<Vec<_>>()
                                .join("\n")
                        };
                        view.wifi_profiles = profiles
                            .as_ref()
                            .map(|items| items.clone())
                            .unwrap_or_default();
                        view.wifi_first_profile = view
                            .wifi_profiles
                            .iter()
                            .find(|item| {
                                item.kind.contains("wireless") || item.kind.contains("wifi")
                            })
                            .map(|item| item.name.clone())
                            .unwrap_or_default();
                        view.wifi_saved_profiles = profiles
                            .map(|items| {
                                if items.is_empty() {
                                    "No saved NetworkManager profiles".to_owned()
                                } else {
                                    items
                                        .iter()
                                        .map(|item| format!("{} · {}", item.name, item.kind))
                                        .collect::<Vec<_>>()
                                        .join("\n")
                                }
                            })
                            .unwrap_or_else(|error| format!("Saved profiles unavailable: {error}"));
                        view.wifi_status =
                            "Live NetworkManager scan and saved-profile inventory".to_owned();
                    }
                    (Err(error), _) => {
                        view.wifi_radio = "Unavailable".to_owned();
                        view.wifi_scan.clear();
                        view.wifi_networks = "No network data".to_owned();
                        view.wifi_saved_profiles = "Saved profile list unavailable".to_owned();
                        view.wifi_first_profile.clear();
                        view.wifi_profiles.clear();
                        view.wifi_status = error.to_string();
                    }
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn activate_first_saved_network(&mut self, cx: &mut Context<Self>) {
        let profile = self.wifi_first_profile.clone();
        self.activate_saved_network_profile(profile, cx);
    }

    fn activate_saved_network_profile(&mut self, profile: String, cx: &mut Context<Self>) {
        if profile.trim().is_empty() {
            self.wifi_status =
                "No saved Wi-Fi profile selected; refresh NetworkManager first".to_owned();
            cx.notify();
            return;
        }
        self.wifi_status = format!("Activating saved profile {profile}…");
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { activate_saved_connection(&profile) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(devices) => {
                        view.wifi_device_status = devices
                            .iter()
                            .map(|device| {
                                format!("{} · {} · {}", device.interface, device.kind, device.state)
                            })
                            .collect::<Vec<_>>()
                            .join("\n");
                        view.wifi_status =
                            "Profile activation completed · NetworkManager device state read back"
                                .to_owned();
                    }
                    Err(error) => view.wifi_status = format!("Profile activation failed: {error}"),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn deactivate_first_saved_network(&mut self, cx: &mut Context<Self>) {
        let profile = self.wifi_first_profile.clone();
        self.deactivate_saved_network_profile(profile, cx);
    }

    fn deactivate_saved_network_profile(&mut self, profile: String, cx: &mut Context<Self>) {
        if profile.trim().is_empty() {
            self.wifi_status = "No saved profile selected; refresh NetworkManager first".to_owned();
            cx.notify();
            return;
        }
        self.wifi_status = format!("Disconnecting saved profile {profile}…");
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx.background_spawn(async move { deactivate_saved_connection(&profile) }).await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(devices) => {
                        view.wifi_device_status = devices.iter().map(|device| format!("{} · {} · {}", device.interface, device.kind, device.state)).collect::<Vec<_>>().join("\n");
                        view.wifi_status = "Profile deactivation completed · NetworkManager device state read back".to_owned();
                    }
                    Err(error) => view.wifi_status = format!("Profile deactivation failed: {error}"),
                }
                cx.notify();
            });
        }).detach();
    }

    fn change_wifi_radio(&mut self, enabled: bool, cx: &mut Context<Self>) {
        self.wifi_status = if enabled {
            "Enabling NetworkManager Wi-Fi radio…".to_owned()
        } else {
            "Disabling NetworkManager Wi-Fi radio…".to_owned()
        };
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { set_wifi_radio(enabled) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.wifi_radio = if snapshot.radio_enabled {
                            "Enabled".to_owned()
                        } else {
                            "Disabled".to_owned()
                        };
                        view.wifi_status =
                            "Wi-Fi radio command completed · state read back".to_owned();
                    }
                    Err(error) => view.wifi_status = format!("Wi-Fi radio change failed: {error}"),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn refresh_bluetooth(&mut self, cx: &mut Context<Self>) {
        self.bluetooth_status = "Querying BlueZ…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { read_bluetooth_snapshot() })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.bluetooth_powered = snapshot
                            .powered
                            .map(|value| if value { "Powered on" } else { "Powered off" })
                            .unwrap_or("No adapter / state unknown")
                            .to_owned();
                        view.bluetooth_inventory = snapshot.device_inventory.clone();
                        view.bluetooth_known_devices = if snapshot.known_devices.is_empty() {
                            "No known/discovered devices".to_owned()
                        } else {
                            format_inventory_lines(&snapshot.known_devices)
                        };
                        view.bluetooth_first_address = snapshot
                            .paired_devices
                            .first()
                            .and_then(|entry| entry.split_whitespace().next())
                            .unwrap_or("")
                            .to_owned();
                        view.bluetooth_devices = if snapshot.paired_devices.is_empty() {
                            "No paired devices".to_owned()
                        } else {
                            format_inventory_lines(&snapshot.paired_devices)
                        };
                        view.bluetooth_status = format!(
                            "BlueZ · adapter: {}",
                            snapshot
                                .adapter_name
                                .unwrap_or_else(|| "unknown".to_owned())
                        );
                    }
                    Err(error) => {
                        view.bluetooth_powered = "Unavailable".to_owned();
                        view.bluetooth_devices = "No device data".to_owned();
                        view.bluetooth_known_devices = "Device inventory unavailable".to_owned();
                        view.bluetooth_first_address.clear();
                        view.bluetooth_status = error.to_string();
                    }
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn change_bluetooth_discovery(&mut self, enabled: bool, cx: &mut Context<Self>) {
        self.bluetooth_status = if enabled {
            "Starting BlueZ discovery…".to_owned()
        } else {
            "Stopping BlueZ discovery…".to_owned()
        };
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { set_bluetooth_discovery(enabled) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.bluetooth_powered = snapshot
                            .powered
                            .map(|value| if value { "Powered on" } else { "Powered off" })
                            .unwrap_or("No adapter / state unknown")
                            .to_owned();
                        view.bluetooth_devices = if snapshot.paired_devices.is_empty() {
                            "No paired devices".to_owned()
                        } else {
                            snapshot.paired_devices.join("\n")
                        };
                        view.bluetooth_status = format!(
                            "Discovery command completed · discovering: {}",
                            snapshot
                                .discovering
                                .map(|value| value.to_string())
                                .unwrap_or_else(|| "unknown".to_owned())
                        );
                    }
                    Err(error) => view.bluetooth_status = format!("Discovery failed: {error}"),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn change_bluetooth_device(
        &mut self,
        address: String,
        connected: bool,
        cx: &mut Context<Self>,
    ) {
        if address.is_empty() {
            self.bluetooth_status = "Select a paired device after refreshing BlueZ".to_owned();
            cx.notify();
            return;
        }
        self.bluetooth_status = if connected {
            format!("Connecting to {address}…")
        } else {
            format!("Disconnecting {address}…")
        };
        cx.notify();
        let worker_address = address.clone();
        cx.spawn(async move |this, cx| {
            let result = cx.background_spawn(async move {
                set_bluetooth_device_connection(&worker_address, connected)
            }).await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.bluetooth_devices = if snapshot.paired_devices.is_empty() {
                            "No paired devices".to_owned()
                        } else {
                            snapshot.paired_devices.join("\n")
                        };
                        view.bluetooth_status = format!("BlueZ action completed for {address}; paired-device inventory refreshed");
                    }
                    Err(error) => view.bluetooth_status = format!("Bluetooth device action failed: {error}"),
                }
                cx.notify();
            });
        }).detach();
    }

    fn pair_bluetooth_device(&mut self, address: String, cx: &mut Context<Self>) {
        if address.is_empty() {
            self.bluetooth_status = "Select a discovered device after refreshing BlueZ".to_owned();
            cx.notify();
            return;
        }
        self.bluetooth_status = format!("Pairing {address} through the BlueZ system agent…");
        cx.notify();
        let worker_address = address.clone();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { pair_bluetooth_device(&worker_address) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.bluetooth_powered = snapshot
                            .powered
                            .map(|value| if value { "Powered on" } else { "Powered off" })
                            .unwrap_or("No adapter / state unknown")
                            .to_owned();
                        view.bluetooth_devices = if snapshot.paired_devices.is_empty() {
                            "No paired devices".to_owned()
                        } else {
                            snapshot.paired_devices.join("\n")
                        };
                        view.bluetooth_known_devices = if snapshot.known_devices.is_empty() {
                            "No known/discovered devices".to_owned()
                        } else {
                            snapshot.known_devices.join("\n")
                        };
                        view.bluetooth_status =
                            format!("Paired {address} · BlueZ inventory read back");
                    }
                    Err(error) => view.bluetooth_status = format!("Pairing failed: {error}"),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn forget_bluetooth_device(&mut self, address: String, cx: &mut Context<Self>) {
        if address.is_empty() {
            self.bluetooth_status = "Choose a paired device to forget".to_owned();
            cx.notify();
            return;
        }
        if self.bluetooth_forget_pending != address {
            self.bluetooth_forget_pending = address.clone();
            self.bluetooth_status = format!(
                "Confirm removal: click Forget again for {address}. This will unpair the device."
            );
            cx.notify();
            return;
        }
        self.bluetooth_forget_pending.clear();
        self.bluetooth_status = format!("Removing paired device {address}…");
        cx.notify();
        let worker_address = address.clone();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { forget_bluetooth_device(&worker_address) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.bluetooth_devices = if snapshot.paired_devices.is_empty() {
                            "No paired devices".to_owned()
                        } else {
                            snapshot.paired_devices.join("\n")
                        };
                        view.bluetooth_known_devices = if snapshot.known_devices.is_empty() {
                            "No known/discovered devices".to_owned()
                        } else {
                            snapshot.known_devices.join("\n")
                        };
                        view.bluetooth_status =
                            format!("BlueZ removed {address}; paired inventory read back");
                    }
                    Err(error) => {
                        view.bluetooth_status = format!("Could not forget {address}: {error}")
                    }
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn change_bluetooth_power(&mut self, enabled: bool, cx: &mut Context<Self>) {
        self.bluetooth_status = if enabled {
            "Powering Bluetooth on…".to_owned()
        } else {
            "Powering Bluetooth off…".to_owned()
        };
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { set_bluetooth_power(enabled) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.bluetooth_powered = snapshot
                            .powered
                            .map(|value| if value { "Powered on" } else { "Powered off" })
                            .unwrap_or("No adapter / state unknown")
                            .to_owned();
                        view.bluetooth_devices = if snapshot.paired_devices.is_empty() {
                            "No paired devices".to_owned()
                        } else {
                            snapshot.paired_devices.join("\n")
                        };
                        view.bluetooth_status =
                            "BlueZ action completed · state verified".to_owned();
                    }
                    Err(error) => view.bluetooth_status = error.to_string(),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn refresh_audio(&mut self, cx: &mut Context<Self>) {
        self.audio_status = "Querying PipeWire default sink and device list…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move {
                    (
                        read_default_audio(),
                        read_audio_devices(),
                        read_default_audio_source(),
                    )
                })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    (Ok(snapshot), devices, source) => {
                        view.audio_volume = format!("{:.0}%", snapshot.volume * 100.0);
                        view.microphone_muted = source
                            .map(|snapshot| {
                                (if snapshot.muted { "Muted" } else { "Not muted" }).to_owned()
                            })
                            .unwrap_or_else(|error| format!("Unavailable · {error}"));

                        view.audio_muted =
                            if snapshot.muted { "Muted" } else { "Not muted" }.to_owned();
                        view.audio_devices = devices
                            .map(|items| {
                                view.audio_inventory = items.clone();
                                view.audio_first_sink =
                                    items.iter().find(|item| !item.is_input).map(|item| item.id);
                                if items.is_empty() {
                                    "No PipeWire devices listed".to_owned()
                                } else {
                                    items
                                        .iter()
                                        .map(|item| {
                                            format!(
                                                "{}{} · {}",
                                                if item.is_default { "Default: " } else { "" },
                                                item.name,
                                                if item.is_input { "Input" } else { "Output" }
                                            )
                                        })
                                        .collect::<Vec<_>>()
                                        .join("\n")
                                }
                            })
                            .unwrap_or_else(|error| {
                                format!("Device inventory unavailable: {error}")
                            });
                        view.audio_status =
                            "Read from wpctl · default output and device inventory".to_owned();
                    }
                    (Err(error), _, source) => {
                        view.audio_status = error.to_string();
                        view.microphone_muted = source
                            .map(|snapshot| {
                                if snapshot.muted { "Muted" } else { "Not muted" }.to_owned()
                            })
                            .unwrap_or_else(|error| format!("Unavailable · {error}"));
                    }
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn select_first_audio_sink(&mut self, cx: &mut Context<Self>) {
        let Some(id) = self.audio_first_sink else {
            self.audio_status = "No output device ID available; refresh audio first".to_owned();
            cx.notify();
            return;
        };
        self.select_audio_sink(id, cx);
    }

    fn select_audio_sink(&mut self, id: u32, cx: &mut Context<Self>) {
        self.audio_status = format!("Selecting PipeWire output {id}…");
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { set_default_audio_device(id) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(devices) => {
                        view.audio_inventory = devices.clone();
                        view.audio_devices = devices
                            .iter()
                            .map(|item| {
                                format!(
                                    "{}{} · {}",
                                    if item.is_default { "Default: " } else { "" },
                                    item.name,
                                    if item.is_input { "Input" } else { "Output" }
                                )
                            })
                            .collect::<Vec<_>>()
                            .join("\n");
                        view.audio_status =
                            "Output selected · PipeWire device inventory verified".to_owned();
                    }
                    Err(error) => view.audio_status = format!("Output selection failed: {error}"),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn select_audio_source(&mut self, id: u32, cx: &mut Context<Self>) {
        self.audio_status = format!("Selecting PipeWire input {id}…");
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { set_default_audio_source(id) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(devices) => {
                        view.audio_inventory = devices.clone();
                        view.audio_devices = devices
                            .iter()
                            .map(|item| {
                                format!(
                                    "{}{} · {}",
                                    if item.is_default { "Default: " } else { "" },
                                    item.name,
                                    if item.is_input { "Input" } else { "Output" }
                                )
                            })
                            .collect::<Vec<_>>()
                            .join("\n");
                        view.audio_status =
                            "Input selected · PipeWire device inventory verified".to_owned();
                    }
                    Err(error) => view.audio_status = format!("Input selection failed: {error}"),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn set_audio_volume_absolute(&mut self, percent: u8, cx: &mut Context<Self>) {
        self.audio_status = format!("Setting output volume to {percent}%…");
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move {
                    set_default_audio_volume((percent as f32 / 100.0).clamp(0.0, 1.5))
                })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.audio_volume = format!("{:.0}%", snapshot.volume * 100.0);
                        view.audio_muted =
                            if snapshot.muted { "Muted" } else { "Not muted" }.to_owned();
                        view.audio_status = "Volume changed · read-back verified".to_owned();
                    }
                    Err(error) => view.audio_status = error.to_string(),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn change_audio_volume(&mut self, delta: f32, cx: &mut Context<Self>) {
        self.audio_status = "Changing output volume…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move {
                    let current = read_default_audio()?;
                    set_default_audio_volume((current.volume + delta).clamp(0.0, 1.5))
                })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.audio_volume = format!("{:.0}%", snapshot.volume * 100.0);
                        view.audio_muted =
                            if snapshot.muted { "Muted" } else { "Not muted" }.to_owned();
                        view.audio_status = "Volume changed · state verified".to_owned();
                    }
                    Err(error) => view.audio_status = error.to_string(),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn change_microphone_mute(&mut self, muted: bool, cx: &mut Context<Self>) {
        self.audio_status = if muted {
            "Muting default PipeWire capture source…".to_owned()
        } else {
            "Unmuting default PipeWire capture source…".to_owned()
        };
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { set_default_audio_source_mute(muted) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.microphone_muted =
                            if snapshot.muted { "Muted" } else { "Not muted" }.to_owned();
                        view.audio_status =
                            "Microphone mute changed · PipeWire state read back".to_owned();
                    }
                    Err(error) => view.audio_status = format!("Microphone mute failed: {error}"),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn change_audio_mute(&mut self, muted: bool, cx: &mut Context<Self>) {
        self.audio_status = "Changing output mute state…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { set_default_audio_mute(muted) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.audio_volume = format!("{:.0}%", snapshot.volume * 100.0);
                        view.audio_muted =
                            if snapshot.muted { "Muted" } else { "Not muted" }.to_owned();
                        view.audio_status = "Mute action completed · state verified".to_owned();
                    }
                    Err(error) => view.audio_status = error.to_string(),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn refresh_media(&mut self, cx: &mut Context<Self>) {
        self.media_status = "Querying MPRIS players…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { read_media_snapshot() })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.media_player = snapshot
                            .player
                            .unwrap_or_else(|| "No active player".to_owned());
                        view.media_status = snapshot
                            .status
                            .unwrap_or_else(|| "Status unavailable".to_owned());
                        view.media_metadata = snapshot
                            .metadata
                            .unwrap_or_else(|| "Metadata unavailable".to_owned());
                        view.media_title =
                            snapshot.title.unwrap_or_else(|| "Unknown track".to_owned());
                        view.media_artist = snapshot
                            .artist
                            .unwrap_or_else(|| "Unknown artist".to_owned());
                        view.media_album =
                            snapshot.album.unwrap_or_else(|| "Unknown album".to_owned());
                    }
                    Err(error) => view.media_status = error.to_string(),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn media_action(&mut self, action: &'static str, cx: &mut Context<Self>) {
        self.media_status = format!("Sending MPRIS action: {action}…");
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { media_transport(action) })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.media_status = match result {
                    Ok(()) => "Transport command sent · refresh to verify player state".to_owned(),
                    Err(error) => error.to_string(),
                };
                cx.notify();
            });
        })
        .detach();
    }

    fn set_hypr_option(&mut self, option: &'static str, enabled: bool, cx: &mut Context<Self>) {
        self.hypr_option_status = format!("Applying {option} = {enabled}…");
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { set_runtime_bool_option(option, enabled) })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.hypr_option_status = match result {
                    Ok(value) => format!("Applied and read back from Hyprland: {value}"),
                    Err(error) => error.to_string(),
                };
                cx.notify();
            });
        })
        .detach();
    }

    fn set_brightness(&mut self, percent: u8, cx: &mut Context<Self>) {
        self.brightness_status = format!("Setting backlight to {percent}%…");
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { set_backlight_brightness(percent) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.brightness_percent = format!("{}%", snapshot.percent);
                        view.brightness_status =
                            "Backlight changed · read-back verified".to_owned();
                    }
                    Err(error) => view.brightness_status = error.to_string(),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn refresh_brightness(&mut self, cx: &mut Context<Self>) {
        self.brightness_status = "Querying backlight…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { read_backlight_brightness() })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.brightness_percent = format!("{}%", snapshot.percent);
                    }
                    Err(error) => view.brightness_status = error.to_string(),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn refresh_noctalia_theme(&mut self, cx: &mut Context<Self>) {
        self.noctalia_status = "Reading Noctalia theme IPC…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { read_noctalia_theme() })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.noctalia_mode = snapshot.mode;
                        view.noctalia_palette = snapshot.palette;
                        view.noctalia_status =
                            "Resolved mode/palette read from Noctalia IPC".to_owned();
                    }
                    Err(error) => view.noctalia_status = error.to_string(),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn set_noctalia_mode(&mut self, mode: &'static str, cx: &mut Context<Self>) {
        self.noctalia_status = format!("Changing Noctalia theme mode to {mode}… (explicit action)");
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { set_noctalia_theme_mode(mode) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.noctalia_mode = snapshot.mode.clone();
                        view.noctalia_palette = snapshot.palette;
                        view.noctalia_status =
                            "Noctalia mode changed · resolved state verified".to_owned();
                        view.set_theme(snapshot.mode == "light", cx);
                    }
                    Err(error) => view.noctalia_status = error.to_string(),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn refresh_time_settings(&mut self, cx: &mut Context<Self>) {
        self.time_status = "Reading system time service…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { read_time_snapshot() })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.timezone = snapshot.timezone;
                        view.ntp_status = format!(
                            "NTP: {} · synchronized: {}",
                            snapshot
                                .ntp_enabled
                                .map(|value| if value { "on" } else { "off" })
                                .unwrap_or("unknown"),
                            snapshot
                                .synchronized
                                .map(|value| if value { "yes" } else { "no" })
                                .unwrap_or("unknown")
                        );
                        view.time_status = "Read from timedatectl".to_owned();
                    }
                    Err(error) => view.time_status = error.to_string(),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn set_ntp(&mut self, enabled: bool, cx: &mut Context<Self>) {
        self.time_status = format!("Setting NTP {}…", if enabled { "on" } else { "off" });
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { set_ntp_enabled(enabled) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(snapshot) => {
                        view.timezone = snapshot.timezone;
                        view.ntp_status = format!(
                            "NTP: {} · synchronized: {}",
                            snapshot
                                .ntp_enabled
                                .map(|value| if value { "on" } else { "off" })
                                .unwrap_or("unknown"),
                            snapshot
                                .synchronized
                                .map(|value| if value { "yes" } else { "no" })
                                .unwrap_or("unknown")
                        );
                        view.time_status = "NTP policy changed · read-back verified".to_owned();
                    }
                    Err(error) => view.time_status = error.to_string(),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn refresh_dnd(&mut self, cx: &mut Context<Self>) {
        self.dnd_status = "Reading Noctalia notification state…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { read_noctalia_dnd() })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(enabled) => {
                        view.dnd_enabled = if enabled {
                            "Do Not Disturb enabled"
                        } else {
                            "Do Not Disturb disabled"
                        }
                        .to_owned();
                        view.dnd_status = "Read from Noctalia IPC".to_owned();
                    }
                    Err(error) => view.dnd_status = error.to_string(),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn set_dnd(&mut self, enabled: bool, cx: &mut Context<Self>) {
        self.dnd_status = format!(
            "Setting Do Not Disturb {}…",
            if enabled { "on" } else { "off" }
        );
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move { set_noctalia_dnd(enabled) })
                .await;
            let _ = this.update(cx, |view, cx| {
                match result {
                    Ok(actual) => {
                        view.dnd_enabled = if actual {
                            "Do Not Disturb enabled"
                        } else {
                            "Do Not Disturb disabled"
                        }
                        .to_owned();
                        view.dnd_status = "DND changed · read-back verified".to_owned();
                    }
                    Err(error) => view.dnd_status = error.to_string(),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn render_control_center(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let control_center_modules = [
            (
                "Wi-Fi",
                "Radio state, connected SSID, nearby networks and secure connect/disconnect. NetworkManager provider required.",
            ),
            (
                "Bluetooth",
                "Adapter state and paired devices through BlueZ. Pairing delegates to the system agent.",
            ),
            (
                "AirDrop",
                "Apple-only feature. Linux nearby-sharing equivalent requires a separate secure provider.",
            ),
            (
                "Focus",
                "Do Not Disturb state and toggle through the active notification daemon, if supported.",
            ),
            (
                "Stage Manager",
                "Apple-only. HyprDesk may offer a separate workspace-focus preset, not a false Stage Manager clone.",
            ),
            (
                "Screen Mirroring",
                "Real display outputs and supported casting providers; AirPlay is not assumed.",
            ),
            (
                "Display",
                "Monitor mode, resolution, scale and brightness only where a real provider supports control.",
            ),
            (
                "Sound",
                "Real PipeWire/PulseAudio output/input, volume, mute and device selection.",
            ),
            (
                "Now Playing",
                "MPRIS player metadata and transport controls only when the player advertises them.",
            ),
        ];
        let other_modules = [
            (
                "Accessibility Shortcuts",
                "Linux accessibility actions and settings handoff when a supported provider is available.",
            ),
            (
                "Battery",
                "UPower/sysfs battery state. Not applicable on desktop hardware without a battery.",
            ),
            (
                "Hearing",
                "Linux audio/accessibility equivalent; availability depends on real audio and device providers.",
            ),
            (
                "Fast User Switching",
                "Delegated to the active session/display manager; no privileged in-process switching.",
            ),
            (
                "Keyboard Brightness",
                "Detected keyboard-backlight control only; unsupported keyboards show unavailable.",
            ),
        ];
        let menu_bar_modules = [
            (
                "Clock",
                "Noctalia owns panel clock rendering; HyprDesk can expose preferences or integration.",
            ),
            (
                "Spotlight",
                "Linux search/launcher equivalent must be separately named and provider-backed.",
            ),
            (
                "Siri",
                "Apple-only. A configured Linux voice assistant may be linked without claiming Siri support.",
            ),
            (
                "Time Machine",
                "Apple-only. Backup status can be shown from a detected Linux backup provider.",
            ),
            (
                "VPN",
                "NetworkManager VPN status and actions only when a safe backend is available.",
            ),
        ];

        let module_group = |title: &'static str,
                            subtitle: &'static str,
                            modules: &[(&'static str, &'static str)]| {
            v_flex()
                .gap_3()
                .child(
                    v_flex()
                        .gap_1()
                        .child(
                            div()
                                .text_lg()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(cx.theme().foreground)
                                .child(title),
                        )
                        .child(
                            div()
                                .text_sm()
                                .text_color(cx.theme().muted_foreground)
                                .child(subtitle),
                        ),
                )
                .children(
                    modules
                        .iter()
                        .map(|(name, description)| info_panel(*name, *description, cx)),
                )
        };

        let quick_tile = |title: &'static str, subtitle: String, body: gpui::AnyElement| {
            v_flex()
                .flex_1()
                .gap_3()
                .p_4()
                .rounded(px(18.))
                .bg(cx.theme().popover)
                .border_1()
                .border_color(cx.theme().border)
                .child(
                    v_flex()
                        .gap_1()
                        .child(
                            div()
                                .font_weight(FontWeight::SEMIBOLD)
                                .text_color(cx.theme().foreground)
                                .child(title),
                        )
                        .child(
                            div()
                                .text_sm()
                                .text_color(cx.theme().muted_foreground)
                                .child(subtitle),
                        ),
                )
                .child(body)
        };

        h_flex()
            .size_full()
            .gap_3()
            .p_5()
            .child(
                v_flex()
                    .w(px(58.))
                    .gap_2()
                    .child(
                        Button::new("cc-rail-all")
                            .primary()
                            .label("All")
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.page = Page::ControlCenter;
                                cx.notify();
                            })),
                    )
                    .child(
                        Button::new("cc-rail-network")
                            .ghost()
                            .label("Wi-Fi")
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.page = Page::Network;
                                view.refresh_wifi(cx);
                                cx.notify();
                            })),
                    )
                    .child(
                        Button::new("cc-rail-bluetooth")
                            .ghost()
                            .label("BT")
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.page = Page::Bluetooth;
                                view.refresh_bluetooth(cx);
                                cx.notify();
                            })),
                    )
                    .child(
                        Button::new("cc-rail-sound")
                            .ghost()
                            .label("Sound")
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.page = Page::Sound;
                                view.refresh_audio(cx);
                                cx.notify();
                            })),
                    )
                    .child(
                        Button::new("cc-rail-display")
                            .ghost()
                            .label("Display")
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.page = Page::Display;
                                view.refresh_brightness(cx);
                                cx.notify();
                            })),
                    )
                    .child(
                        Button::new("cc-rail-focus")
                            .ghost()
                            .label("Focus")
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.page = Page::ControlCenter;
                                view.refresh_dnd(cx);
                                cx.notify();
                            })),
                    ),
            )
            .child(
                v_flex()
                    .flex_1()
                    .size_full()
                    .gap_4()
                    .p_5()
                    .child(
                h_flex()
                    .items_center()
                    .justify_between()
                    .child(
                        v_flex()
                            .gap_1()
                            .child(
                                div()
                                    .text_2xl()
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(cx.theme().foreground)
                                    .child("Control Center"),
                            )
                            .child(
                                div()
                                    .text_sm()
                                    .text_color(cx.theme().muted_foreground)
                                    .child("Quick controls · live Linux providers"),
                            ),
                    )
                    .child(
                        Button::new("control-center-refresh")
                            .ghost()
                            .label("Refresh")
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.refresh_wifi(cx);
                                view.refresh_bluetooth(cx);
                                view.refresh_audio(cx);
                                view.refresh_media(cx);
                                view.refresh_brightness(cx);
                                view.refresh_dnd(cx);
                            })),
                    ),
            )
            .child(
                h_flex()
                    .gap_3()
                    .child(quick_tile(
                        "Wi-Fi",
                        self.wifi_radio.clone(),
                        v_flex()
                            .gap_2()
                            .child(
                                div()
                                    .text_sm()
                                    .text_color(cx.theme().foreground)
                                    .child(self.wifi_networks.clone()),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(cx.theme().muted_foreground)
                                    .child("Nearby scanned networks"),
                            )
                            .child(
                                v_flex().gap_1().children(
                                    self.wifi_scan.iter().enumerate().map(|(index, network)| {
                                        let profile = self
                                            .wifi_profiles
                                            .iter()
                                            .find(|profile| profile.name == network.ssid)
                                            .map(|profile| profile.name.clone());
                                        let target = profile.clone().unwrap_or_default();
                                        let label = format!(
                                            "{}{} · {}% · {}",
                                            if network.in_use { "● " } else { "" },
                                            network.ssid,
                                            network.signal_percent.unwrap_or(0),
                                            if profile.is_some() {
                                                "Saved · Connect"
                                            } else {
                                                "Not saved · connect unavailable"
                                            }
                                        );
                                        h_flex()
                                            .items_center()
                                            .justify_between()
                                            .gap_2()
                                            .child(
                                                div()
                                                    .flex_1()
                                                    .min_w_0()
                                                    .text_xs()
                                                    .text_color(cx.theme().foreground)
                                                    .child(label),
                                            )
                                            .child(
                                                Button::new(format!("cc-wifi-scan-connect-{index}"))
                                                    .ghost()
                                                    .label("Connect")
                                                    .disabled(target.is_empty())
                                                    .on_click(cx.listener(move |view, _, _, cx| {
                                                        view.activate_saved_network_profile(
                                                            target.clone(),
                                                            cx,
                                                        )
                                                    })),
                                            )
                                    }),
                            ),
                            )
                            .child(
                                v_flex().gap_1().children(self.wifi_profiles.iter().enumerate().map(|(index, profile)| {
                                    let activate_name = profile.name.clone();
                                    let disconnect_name = profile.name.clone();
                                    h_flex().items_center().justify_between().gap_2()
                                        .child(div().flex_1().min_w_0().text_xs().text_color(cx.theme().foreground).child(profile.name.clone()))
                                        .child(Button::new(format!("cc-wifi-profile-up-{index}")).ghost().label("Connect").on_click(cx.listener(move |view, _, _, cx| view.activate_saved_network_profile(activate_name.clone(), cx))))
                                        .child(Button::new(format!("cc-wifi-profile-down-{index}")).ghost().label("Disconnect").on_click(cx.listener(move |view, _, _, cx| view.deactivate_saved_network_profile(disconnect_name.clone(), cx))))
                                })),
                            )
                            .child(
                                h_flex()
                                    .gap_2()
                                    .child(
                                        Button::new("cc-wifi-on")
                                            .ghost()
                                            .label("On")
                                            .on_click(cx.listener(|view, _, _, cx| view.change_wifi_radio(true, cx))),
                                    )
                                    .child(
                                        Button::new("cc-wifi-off")
                                            .ghost()
                                            .label("Off")
                                            .on_click(cx.listener(|view, _, _, cx| view.change_wifi_radio(false, cx))),
                                    )
                                    .child(
                                        Button::new("cc-wifi-refresh")
                                            .ghost()
                                            .label("Scan")
                                            .on_click(cx.listener(|view, _, _, cx| view.refresh_wifi(cx))),
                                    ),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(cx.theme().muted_foreground)
                                    .child(self.wifi_status.clone()),
                            )
                            .into_any(),
                    ))
                    .child(quick_tile(
                        "Bluetooth",
                        self.bluetooth_powered.clone(),
                        v_flex()
                            .gap_2()
                            .child(
                                div()
                                    .text_sm()
                                    .text_color(cx.theme().foreground)
                                    .child(self.bluetooth_devices.clone()),
                            )
                            .child(
                                v_flex().gap_1().children(self.bluetooth_inventory.iter().enumerate().map(|(index, device)| {
                                    let address = device.address.clone();
                                    let connected = device.connected;
                                    let display = format!("{} · {}", device.name, if connected { "Connected" } else if device.paired { "Paired" } else { "Discovered" });
                                    let connect_address = address.clone();
                                    let disconnect_address = address.clone();
                                    h_flex().items_center().justify_between().gap_2()
                                        .child(div().flex_1().min_w_0().text_xs().text_color(cx.theme().foreground).child(display))
                                        .child(Button::new(format!("cc-bt-connect-{index}")).ghost().label("Connect").disabled(!device.paired || connected).on_click(cx.listener(move |view, _, _, cx| view.change_bluetooth_device(connect_address.clone(), true, cx))))
                                        .child(Button::new(format!("cc-bt-disconnect-{index}")).ghost().label("Disconnect").disabled(!connected).on_click(cx.listener(move |view, _, _, cx| view.change_bluetooth_device(disconnect_address.clone(), false, cx))))
                                })),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(cx.theme().muted_foreground)
                                    .child("Discovered devices · pair via system agent"),
                            )
                            .child(
                                v_flex().gap_1().children(
                                    self.bluetooth_inventory.iter().enumerate().map(|(index, device)| {
                                        let address = device.address.clone();
                                        let is_paired = device.paired;
                                        h_flex()
                                            .items_center()
                                            .justify_between()
                                            .gap_2()
                                            .child(div().flex_1().min_w_0().text_xs().text_color(cx.theme().foreground)
                                                .child(format!("{} · {} · {}", device.name, device.address, if !device.paired { "Trust state unknown" } else if device.trusted { "Trusted" } else { "Not trusted" })))
                                            .child(Button::new(format!("cc-bt-pair-{index}")).ghost().label(if is_paired { "Paired" } else { "Pair" })
                                                .disabled(is_paired)
                                                .on_click(cx.listener(move |view, _, _, cx| view.pair_bluetooth_device(address.clone(), cx))))
                                    }),
                            ),
                            )
                            .child(
                                h_flex()
                                    .gap_2()
                                    .child(
                                        Button::new("cc-bt-on")
                                            .ghost()
                                            .label("On")
                                            .on_click(cx.listener(|view, _, _, cx| view.change_bluetooth_power(true, cx))),
                                    )
                                    .child(
                                        Button::new("cc-bt-off")
                                            .ghost()
                                            .label("Off")
                                            .on_click(cx.listener(|view, _, _, cx| view.change_bluetooth_power(false, cx))),
                                    )
                                    .child(
                                        Button::new("cc-bt-scan")
                                            .ghost()
                                            .label("Discover")
                                            .on_click(cx.listener(|view, _, _, cx| view.change_bluetooth_discovery(true, cx))),
                                    )
                                    .child(
                                        Button::new("cc-bt-refresh")
                                            .ghost()
                                            .label("Refresh")
                                            .on_click(cx.listener(|view, _, _, cx| view.refresh_bluetooth(cx))),
                                    ),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(cx.theme().muted_foreground)
                                    .child(self.bluetooth_status.clone()),
                            )
                            .into_any(),
                    )),
            )
            .child(
                h_flex()
                    .gap_3()
                    .child(quick_tile(
                        "Sound",
                        format!("{} · {}", self.audio_volume, self.audio_muted),
                        v_flex()
                            .gap_2()
                            .child(
                                div()
                                    .text_sm()
                                    .text_color(cx.theme().foreground)
                                    .child(self.audio_devices.clone()),
                            )
                            .child(
                                h_flex()
                                    .gap_2()
                                    .child(
                                        Button::new("cc-volume-down")
                                            .ghost()
                                            .label("Volume −")
                                            .on_click(cx.listener(|view, _, _, cx| view.change_audio_volume(-0.05, cx))),
                                    )
                                    .child(
                                        Button::new("cc-volume-up")
                                            .ghost()
                                            .label("Volume +")
                                            .on_click(cx.listener(|view, _, _, cx| view.change_audio_volume(0.05, cx))),
                                    )
                                    .child(
                                        Button::new("cc-mute")
                                            .ghost()
                                            .label("Mute")
                                            .on_click(cx.listener(|view, _, _, cx| view.change_audio_mute(true, cx))),
                                    )
                                    .child(
                                        Button::new("cc-audio-refresh")
                                            .ghost()
                                            .label("Refresh")
                                            .on_click(cx.listener(|view, _, _, cx| view.refresh_audio(cx))),
                                    ),
                            )
                            .child(
                                Slider::new(&self.audio_slider)
                                    .flex_1()
                                    .text_color(cx.theme().primary),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(cx.theme().muted_foreground)
                                    .child(self.audio_status.clone()),
                            )
                            .into_any(),
                    ))
                    .child(quick_tile(
                        "Microphone",
                        self.microphone_muted.clone(),
                        v_flex()
                            .gap_2()
                            .child(
                                div()
                                    .text_sm()
                                    .text_color(cx.theme().foreground)
                                    .child(format!(
                                        "Default capture source · {}",
                                        self.microphone_muted
                                    )),
                            )
                            .child(
                                Button::new("cc-microphone-mute")
                                    .ghost()
                                    .label(if self.microphone_muted == "Muted" {
                                        "Unmute"
                                    } else {
                                        "Mute"
                                    })
                                    .disabled(
                                        self.microphone_muted == "—"
                                            || self.microphone_muted.starts_with("Unavailable"),
                                    )
                                    .on_click(cx.listener(|view, _, _, cx| {
                                        let muted = view.microphone_muted != "Muted";
                                        view.change_microphone_mute(muted, cx);
                                    })),
                            )
                            .into_any(),
                    ))
                    .child(quick_tile(
                        "Focus",
                        self.dnd_enabled.clone(),
                        v_flex()
                            .gap_2()
                            .child(
                                h_flex()
                                    .gap_2()
                                    .child(
                                        Button::new("cc-focus-on")
                                            .ghost()
                                            .label("Do Not Disturb")
                                            .on_click(cx.listener(|view, _, _, cx| view.set_dnd(true, cx))),
                                    )
                                    .child(
                                        Button::new("cc-focus-off")
                                            .ghost()
                                            .label("Turn Off")
                                            .on_click(cx.listener(|view, _, _, cx| view.set_dnd(false, cx))),
                                    )
                                    .child(
                                        Button::new("cc-focus-refresh")
                                            .ghost()
                                            .label("Refresh")
                                            .on_click(cx.listener(|view, _, _, cx| view.refresh_dnd(cx))),
                                    ),
                            )
                            .child(
                                div()
                                    .text_xs()
                                    .text_color(cx.theme().muted_foreground)
                                    .child(self.dnd_status.clone()),
                            )
                            .into_any(),
                    )),
            )
            .child(
                h_flex()
                    .gap_3()
                    .child(quick_tile(
                        "Display",
                        format!("Brightness · {}", self.brightness_percent),
                        v_flex()
                            .gap_2()
                            .child(
                                Slider::new(&self.brightness_slider)
                                    .flex_1()
                                    .text_color(cx.theme().primary),
                            )
                            .child(
                                h_flex()
                                    .gap_2()
                                    .child(
                                        Button::new("cc-brightness-50")
                                            .ghost()
                                            .label("50%")
                                            .on_click(cx.listener(|view, _, _, cx| {
                                                view.set_brightness(50, cx)
                                            })),
                                    )
                                    .child(
                                        Button::new("cc-brightness-75")
                                            .ghost()
                                            .label("75%")
                                            .on_click(cx.listener(|view, _, _, cx| {
                                                view.set_brightness(75, cx)
                                            })),
                                    )
                                    .child(
                                        Button::new("cc-display-refresh")
                                            .ghost()
                                            .label("Refresh")
                                            .on_click(cx.listener(|view, _, _, cx| {
                                                view.refresh_brightness(cx)
                                            })),
                                    )
                                    .into_any(),
                            )
                            .into_any_element(),
                    ))
                    .child(quick_tile(
                        "Now Playing",
                        self.media_metadata.clone(),
                        v_flex()
                            .gap_2()
                            .child(
                                div()
                                    .text_sm()
                                    .text_color(cx.theme().muted_foreground)
                                    .child(format!("{} · {}", self.media_player, self.media_status)),
                            )
                            .child(
                                h_flex()
                                    .gap_2()
                                    .child(
                                        Button::new("cc-media-prev")
                                            .ghost()
                                            .label("Previous")
                                            .on_click(cx.listener(|view, _, _, cx| view.media_action("previous", cx))),
                                    )
                                    .child(
                                        Button::new("cc-media-toggle")
                                            .ghost()
                                            .label("Play / Pause")
                                            .on_click(cx.listener(|view, _, _, cx| view.media_action("play-pause", cx))),
                                    )
                                    .child(
                                        Button::new("cc-media-next")
                                            .ghost()
                                            .label("Next")
                                            .on_click(cx.listener(|view, _, _, cx| view.media_action("next", cx))),
                                    )
                                    .child(
                                        Button::new("cc-media-refresh")
                                            .ghost()
                                            .label("Refresh")
                                            .on_click(cx.listener(|view, _, _, cx| view.refresh_media(cx))),
                                    ),
                            )
                            .into_any(),
                    )),
            )
            .child(
                div()
                    .text_xs()
                    .text_color(cx.theme().muted_foreground)
                    .child("Provider details appear only when needed. Apple-only features are labeled unsupported on Linux; no demo state is shown."),
            )
            .child(module_group("Control Center Modules", "Available quick-access modules and Linux-native equivalents", &control_center_modules))
            .child(module_group("Other Modules", "Optional modules and system-settings handoffs", &other_modules))
            .child(module_group("Menu Bar Only", "Shell-owned items and integrations", &menu_bar_modules))
                    .into_any_element(),
            )
            .into_any_element()
    }

    fn render_activity(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let mut processes = self.system_snapshot.process_inventory.clone();
        if self.process_sort_name {
            processes.sort_by(|left, right| {
                left.name
                    .to_lowercase()
                    .cmp(&right.name.to_lowercase())
                    .then(left.pid.cmp(&right.pid))
            });
        } else {
            processes.sort_by(|left, right| {
                right
                    .resident_kib
                    .cmp(&left.resident_kib)
                    .then(left.pid.cmp(&right.pid))
            });
        }
        v_flex()
            .size_full()
            .gap_5()
            .p_6()
            .child(
                div()
                    .text_2xl()
                    .font_weight(FontWeight::BOLD)
                    .text_color(cx.theme().foreground)
                    .child("Activity Center"),
            )
            .child(
                div()
                    .text_sm()
                    .text_color(cx.theme().muted_foreground)
                    .child(self.system_snapshot.status.clone()),
            )
            .child(
                h_flex()
                    .gap_3()
                    .child(metric_card(
                        "CPU LOAD",
                        self.system_snapshot.cpu_percent.clone(),
                        "Measured from procfs counter deltas",
                        cx,
                    ))
                    .child(metric_card(
                        "RAM",
                        self.system_snapshot.memory_percent.clone(),
                        "Used / total",
                        cx,
                    )),
            )
            .child(
                h_flex()
                    .gap_3()
                    .child(metric_card(
                        "MEMORY USED",
                        self.system_snapshot.memory_used.clone(),
                        "MemTotal minus MemAvailable",
                        cx,
                    ))
                    .child(metric_card(
                        "MEMORY TOTAL",
                        self.system_snapshot.memory_total.clone(),
                        "Physical memory",
                        cx,
                    )),
            )
            .child(
                h_flex()
                    .gap_3()
                    .child(metric_card(
                        "SWAP USED",
                        self.system_snapshot.swap_used.clone(),
                        "Used / total",
                        cx,
                    ))
                    .child(metric_card(
                        "SWAP TOTAL",
                        self.system_snapshot.swap_total.clone(),
                        "Swap capacity",
                        cx,
                    )),
            )
            .child(info_panel(
                "System uptime",
                &self.system_snapshot.uptime,
                cx,
            ))
            .child(info_panel(
                "Battery / UPS",
                &self.system_snapshot.battery,
                cx,
            ))
            .child(
                v_flex()
                    .gap_2()
                    .p_4()
                    .rounded(px(16.))
                    .bg(cx.theme().popover)
                    .border_1()
                    .border_color(cx.theme().border)
                    .child(
                        h_flex()
                            .items_center()
                            .justify_between()
                            .child(
                                div()
                                    .font_weight(FontWeight::SEMIBOLD)
                                    .text_color(cx.theme().foreground)
                                    .child("Process table · up to 20 processes"),
                            )
                            .child(
                                Button::new("process-sort")
                                    .ghost()
                                    .label(if self.process_sort_name {
                                        "Sort by memory"
                                    } else {
                                        "Sort by name"
                                    })
                                    .on_click(cx.listener(|view, _, _, cx| {
                                        view.process_sort_name = !view.process_sort_name;
                                        cx.notify();
                                    })),
                            ),
                    )
                    .child(
                        h_flex()
                            .items_center()
                            .gap_3()
                            .child(
                                div()
                                    .w(px(70.))
                                    .text_xs()
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(cx.theme().muted_foreground)
                                    .child("PID"),
                            )
                            .child(
                                div()
                                    .flex_1()
                                    .text_xs()
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(cx.theme().muted_foreground)
                                    .child("Process"),
                            )
                            .child(
                                div()
                                    .w(px(100.))
                                    .text_xs()
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(cx.theme().muted_foreground)
                                    .child("RSS"),
                            )
                            .child(
                                div()
                                    .w(px(60.))
                                    .text_xs()
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(cx.theme().muted_foreground)
                                    .child("State"),
                            ),
                    ),
            )
            .children(processes.iter().map(|process| {
                h_flex()
                    .items_center()
                    .gap_3()
                    .p_2()
                    .rounded(px(8.))
                    .child(
                        div()
                            .w(px(70.))
                            .text_sm()
                            .text_color(cx.theme().muted_foreground)
                            .child(process.pid.to_string()),
                    )
                    .child(
                        div()
                            .flex_1()
                            .min_w_0()
                            .text_sm()
                            .text_color(cx.theme().foreground)
                            .child(process.name.clone()),
                    )
                    .child(
                        div()
                            .w(px(100.))
                            .text_sm()
                            .text_color(cx.theme().muted_foreground)
                            .child(
                                process
                                    .resident_kib
                                    .map(format_kib)
                                    .unwrap_or_else(|| "RSS n/a".to_owned()),
                            ),
                    )
                    .child(
                        div()
                            .w(px(60.))
                            .text_sm()
                            .text_color(cx.theme().muted_foreground)
                            .child(process.state.clone().unwrap_or_else(|| "—".to_owned())),
                    )
            }))
            .child(
                div()
                    .text_xs()
                    .text_color(cx.theme().muted_foreground)
                    .child(self.system_snapshot.processes.clone()),
            )
            .child(info_panel(
                "GPU / VRAM / temperature",
                &self.system_snapshot.gpu,
                cx,
            ))
    }

    fn render_content(&self, cx: &mut Context<Self>) -> impl IntoElement {
        match self.page {
            Page::Home => self.render_home(cx).into_any_element(),
            Page::Launcher => self.render_launcher(cx).into_any_element(),
            Page::ControlCenter => self.render_control_center(cx).into_any_element(),
            Page::BackupRestore => self.render_backup_restore(cx).into_any_element(),
            Page::Profiles => self.render_profiles(cx).into_any_element(),
            Page::About => self.render_about(cx).into_any_element(),
            Page::Diagnostics => self.render_diagnostics(cx).into_any_element(),
            Page::Activity => self.render_activity(cx).into_any_element(),

            Page::Network => v_flex().size_full().gap_5().p_6()
                .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Network"))
                .child(info_panel("NetworkManager status", &self.wifi_status, cx))
                .child(metric_card("WI-FI RADIO", self.wifi_radio.clone(), "Actual NetworkManager radio state", cx))
                .child(info_panel("Visible networks", &self.wifi_networks, cx))
                .child(info_panel("Saved profiles", &self.wifi_saved_profiles, cx))
                .child(info_panel("Network interfaces", &self.wifi_device_status, cx))
                .child(h_flex().gap_2()
                    .child(Button::new("network-power-on").ghost().label("Enable Wi-Fi").on_click(cx.listener(|view, _, _, cx| view.change_wifi_radio(true, cx))))
                    .child(Button::new("network-power-off").ghost().label("Disable Wi-Fi").on_click(cx.listener(|view, _, _, cx| view.change_wifi_radio(false, cx))))
                    .child(Button::new("network-refresh").ghost().label("Refresh networks").on_click(cx.listener(|view, _, _, cx| view.refresh_wifi(cx)))))
                .child(v_flex().gap_2().children(self.wifi_profiles.iter().enumerate().map(|(index, profile)| {
                    let activate_name = profile.name.clone();
                    let disconnect_name = profile.name.clone();
                    h_flex().items_center().justify_between().gap_2().p_2().rounded(px(10.)).bg(cx.theme().popover)
                        .child(div().flex_1().min_w_0().text_sm().text_color(cx.theme().foreground).child(format!("{} · {}", profile.name, profile.kind)))
                        .child(Button::new(format!("network-activate-{index}")).ghost().label("Connect").on_click(cx.listener(move |view, _, _, cx| view.activate_saved_network_profile(activate_name.clone(), cx))))
                        .child(Button::new(format!("network-disconnect-{index}")).ghost().label("Disconnect").on_click(cx.listener(move |view, _, _, cx| view.deactivate_saved_network_profile(disconnect_name.clone(), cx))))
                })))
                .into_any_element(),
            Page::Bluetooth => v_flex().size_full().gap_5().p_6()
                .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Bluetooth"))
                .child(info_panel("BlueZ adapter", &self.bluetooth_status, cx))
                .child(metric_card("RADIO", self.bluetooth_powered.clone(), "Verified adapter state", cx))
                .child(info_panel("Known and discovered devices", &self.bluetooth_known_devices, cx))
                .child(v_flex().gap_2().children(self.bluetooth_inventory.iter().enumerate().map(|(index, device)| {
                    let address = device.address.clone();
                    let display = format!("{} · {}", device.name, if device.connected { "Connected" } else if device.paired { "Paired" } else { "Discovered" });
                    let connect_address = address.clone();
                    let disconnect_address = address.clone();
                    let connected = device.connected;
                    h_flex().items_center().justify_between().gap_2().p_2().rounded(px(10.)).bg(cx.theme().popover)
                        .child(div().flex_1().min_w_0().text_sm().text_color(cx.theme().foreground).child(display))
                        .child(Button::new(format!("bt-page-connect-{index}")).ghost().label(if connected { "Connected" } else { "Connect" }).disabled(address.is_empty() || connected).on_click(cx.listener(move |view, _, _, cx| view.change_bluetooth_device(connect_address.clone(), true, cx))))
                        .child(Button::new(format!("bt-page-disconnect-{index}")).ghost().label("Disconnect").disabled(address.is_empty() || !connected).on_click(cx.listener(move |view, _, _, cx| view.change_bluetooth_device(disconnect_address.clone(), false, cx))))
                        .child(Button::new(format!("bt-page-forget-{index}")).ghost().label(if self.bluetooth_forget_pending == address { "Confirm Forget" } else { "Forget" }).disabled(address.is_empty()).on_click(cx.listener(move |view, _, _, cx| view.forget_bluetooth_device(address.clone(), cx))))
                })))
                .child(h_flex().gap_2()
                    .child(Button::new("bluetooth-page-power-on").ghost().label("Power on").on_click(cx.listener(|view, _, _, cx| view.change_bluetooth_power(true, cx))))
                    .child(Button::new("bluetooth-page-power-off").ghost().label("Power off").on_click(cx.listener(|view, _, _, cx| view.change_bluetooth_power(false, cx))))
                    .child(Button::new("bluetooth-page-scan-on").ghost().label("Start scan").on_click(cx.listener(|view, _, _, cx| view.change_bluetooth_discovery(true, cx))))
                    .child(Button::new("bluetooth-page-scan-off").ghost().label("Stop scan").on_click(cx.listener(|view, _, _, cx| view.change_bluetooth_discovery(false, cx))))
                    .child(Button::new("bluetooth-page-refresh").ghost().label("Refresh").on_click(cx.listener(|view, _, _, cx| view.refresh_bluetooth(cx)))))
                .into_any_element(),
            Page::InputDevices => v_flex().size_full().gap_5().p_6()
                .child(v_flex().gap_1()
                    .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Input Devices Studio"))
                    .child(div().text_sm().text_color(cx.theme().muted_foreground).child("Live input inventory from PipeWire/WirePlumber; device selection changes the active microphone.")))
                .child(info_panel("Audio provider", &self.audio_status, cx))
                .child(info_panel("Default microphone", &self.audio_muted, cx))
                .child(v_flex().gap_2().children(self.audio_inventory.iter().filter(|device| device.is_input).enumerate().map(|(index, device)| {
                    let id = device.id;
                    h_flex().items_center().justify_between().gap_3().p_4().rounded(px(14.)).bg(cx.theme().popover).border_1().border_color(cx.theme().border)
                        .child(v_flex().flex_1().gap_1()
                            .child(div().text_sm().font_weight(FontWeight::SEMIBOLD).text_color(cx.theme().foreground).child(device.name.clone()))
                            .child(div().text_xs().text_color(cx.theme().muted_foreground).child(format!("PipeWire device ID {} · {}", id, if device.is_default { "Default source" } else { "Available source" }))))
                        .child(Button::new(format!("input-source-{index}")).primary().label(if device.is_default { "Active" } else { "Set default" }).disabled(device.is_default).on_click(cx.listener(move |view, _, _, cx| view.select_audio_source(id, cx))))
                })))
                .child(Button::new("input-refresh").ghost().label("Refresh input inventory").on_click(cx.listener(|view, _, _, cx| view.refresh_audio(cx))))
                .into_any_element(),
            Page::Integration => v_flex().size_full().gap_5().p_6()
                .child(v_flex().gap_1()
                    .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Hyprland Integration Engine"))
                    .child(div().text_sm().text_color(cx.theme().muted_foreground).child("Live IPC-backed compositor integration, safe configuration apply and provider capability discovery.")))
                .child(metric_card("IPC CONNECTION", self.snapshot.status.clone(), "Live Hyprland socket2 session", cx))
                .child(info_panel("Hyprland version", &self.snapshot.version, cx))
                .child(info_panel("Monitor inventory", &self.snapshot.monitors_summary, cx))
                .child(info_panel("Workspace inventory", &self.snapshot.workspaces_summary, cx))
                .child(info_panel("Client inventory", &self.snapshot.windows_summary, cx))
                .child(info_panel("Provider discovery", &provider_diagnostics(), cx))
                .child(info_panel("Integration safety", "Config changes use validation, automatic backup, reload, IPC verification and rollback on failure.", cx))
                .child(h_flex().gap_2()
                    .child(Button::new("integration-refresh").primary().label("Refresh IPC & providers").on_click(cx.listener(|view, _, _, cx| { view.refresh_now(cx); })))
                    .child(Button::new("integration-open-config").ghost().label("Open Config Studio").on_click(cx.listener(|view, _, _, cx| { view.page = Page::ConfigEditor; cx.notify(); }))))
                .into_any_element(),
            Page::Sound => v_flex().size_full().gap_5().p_6()
                .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Sound"))
                .child(info_panel("PipeWire / WirePlumber", &self.audio_status, cx))
                .child(metric_card("DEFAULT OUTPUT", self.audio_volume.clone(), "Current volume", cx))
                .child(info_panel("Mute", &self.audio_muted, cx))
                .child(info_panel("Output and input inventory", &self.audio_devices, cx))
                .child(v_flex().gap_2().children(self.audio_inventory.iter().filter(|item| !item.is_input).enumerate().map(|(index, device)| {
                    let id = device.id;
                    h_flex().items_center().justify_between().gap_2().p_2().rounded(px(10.)).bg(cx.theme().popover)
                        .child(div().flex_1().min_w_0().text_sm().text_color(cx.theme().foreground).child(format!("{}{} · ID {}", if device.is_default { "Current output · " } else { "" }, device.name, device.id)))
                        .child(Button::new(format!("sound-select-output-{index}")).ghost().label(if device.is_default { "Selected" } else { "Use output" }).disabled(device.is_default).on_click(cx.listener(move |view, _, _, cx| view.select_audio_sink(id, cx))))
                })))
                .child(div().text_sm().text_color(cx.theme().foreground).child("Input devices · default microphone"))
                .child(v_flex().gap_2().children(self.audio_inventory.iter().filter(|item| item.is_input).enumerate().map(|(index, device)| {
                    let id = device.id;
                    h_flex().items_center().justify_between().gap_2().p_2().rounded(px(10.)).bg(cx.theme().popover)
                        .child(div().flex_1().min_w_0().text_sm().text_color(cx.theme().foreground).child(format!("{}{} · ID {}", if device.is_default { "Current input · " } else { "" }, device.name, device.id)))
                        .child(Button::new(format!("sound-select-input-{index}")).ghost().label(if device.is_default { "Selected" } else { "Use input" }).disabled(device.is_default).on_click(cx.listener(move |view, _, _, cx| view.select_audio_source(id, cx))))
                })))
                .child(h_flex().gap_2()
                    .child(Button::new("sound-volume-down").ghost().label("Volume −").on_click(cx.listener(|view, _, _, cx| view.change_audio_volume(-0.05, cx))))
                    .child(Button::new("sound-volume-up").ghost().label("Volume +").on_click(cx.listener(|view, _, _, cx| view.change_audio_volume(0.05, cx))))
                    .child(Button::new("sound-unmute").ghost().label("Unmute").on_click(cx.listener(|view, _, _, cx| view.change_audio_mute(false, cx))))
                    .child(Button::new("sound-mute").ghost().label("Mute").on_click(cx.listener(|view, _, _, cx| view.change_audio_mute(true, cx))))
                    .child(Button::new("sound-select-default").ghost().label("Select first listed output").on_click(cx.listener(|view, _, _, cx| view.select_first_audio_sink(cx))))
                    .child(Button::new("sound-refresh").ghost().label("Refresh devices").on_click(cx.listener(|view, _, _, cx| view.refresh_audio(cx)))))
                .into_any_element(),
            Page::Display => v_flex().size_full().gap_5().p_6()
                .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Display & Desktop"))
                .child(info_panel("Hyprland monitor outputs", &self.snapshot.monitors_summary, cx))
                .child(info_panel("Backlight provider", &self.brightness_status, cx))
                .child(metric_card("BACKLIGHT", self.brightness_percent.clone(), "Detected writable device brightness", cx))
                .child(h_flex().gap_2()
                    .child(Button::new("display-brightness-low").ghost().label("25%").on_click(cx.listener(|view, _, _, cx| view.set_brightness(25, cx))))
                    .child(Button::new("display-brightness-mid").ghost().label("50%").on_click(cx.listener(|view, _, _, cx| view.set_brightness(50, cx))))
                    .child(Button::new("display-brightness-high").ghost().label("75%").on_click(cx.listener(|view, _, _, cx| view.set_brightness(75, cx))))
                    .child(Button::new("display-brightness-max").ghost().label("100%").on_click(cx.listener(|view, _, _, cx| view.set_brightness(100, cx))))
                    .child(Button::new("display-refresh").ghost().label("Refresh monitor/backlight").on_click(cx.listener(|view, _, _, cx| { view.refresh_now(cx); view.refresh_brightness(cx); }))))
                .child(info_panel("Desktop focus / DND", &self.dnd_status, cx))
                .child(h_flex().gap_2()
                    .child(Button::new("display-dnd-on").ghost().label("Enable DND").on_click(cx.listener(|view, _, _, cx| view.set_dnd(true, cx))))
                    .child(Button::new("display-dnd-off").ghost().label("Disable DND").on_click(cx.listener(|view, _, _, cx| view.set_dnd(false, cx))))
                    .child(Button::new("display-refresh-dnd").ghost().label("Refresh DND").on_click(cx.listener(|view, _, _, cx| view.refresh_dnd(cx)))))
                .into_any_element(),
            Page::Appearance => self.render_appearance_settings(cx).into_any_element(),
            Page::ThemeStudio => self.render_appearance(cx).into_any_element(),
            Page::AnimationStudio => self.render_animation_studio(cx).into_any_element(),
            Page::LayoutStudio => self.render_layout_studio(cx).into_any_element(),
            Page::Windows => v_flex()
                .size_full()
                .gap_5()
                .p_6()
                .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Window Studio"))
                .child(info_panel("Live window controls", "Each row is sourced from Hyprland clients IPC. Focus and close actions target that row's compositor address; closing a window may discard unsaved application work.", cx))
                .child(metric_card("CURRENT WINDOWS", self.snapshot.windows.map(|v| v.to_string()).unwrap_or_else(|| "—".to_owned()), "Real Hyprland client count", cx))
                .child(v_flex().gap_2().children(self.snapshot.windows_inventory.iter().enumerate().map(|(index, window)| {
                    let address_focus = window.address.clone();
                    let address_close = window.address.clone();
                    h_flex().items_center().justify_between().gap_3().p_3().rounded(px(12.)).bg(cx.theme().popover).border_1().border_color(cx.theme().border)
                        .child(v_flex().flex_1().min_w_0().gap_1()
                            .child(div().font_weight(FontWeight::SEMIBOLD).text_color(cx.theme().foreground).child(window.class.clone()))
                            .child(div().text_sm().text_color(cx.theme().muted_foreground).child(window.title.clone()))
                            .child(div().text_xs().text_color(cx.theme().muted_foreground).child(format!("Workspace {} · {}", window.workspace, window.address))))
                        .child(Button::new(format!("focus-client-{index}")).ghost().label("Focus").on_click(cx.listener(move |view, _, _, cx| view.focus_window_address(address_focus.clone(), cx))))
                        .child(Button::new(format!("close-client-{index}")).ghost().label("Close").on_click(cx.listener(move |view, _, _, cx| view.close_window_address(address_close.clone(), cx))))
                })))
                .into_any_element(),
            Page::ConfigEditor => self.render_config_editor(cx).into_any_element(),
            Page::WindowRules => v_flex().size_full().gap_5().p_6()
                    .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Window Rules Studio"))
                    .child(info_panel("Active config source", &self.window_rules_path, cx))
                    .child(info_panel("Detected rule directives", &self.window_rules_inventory, cx))
                    .child(info_panel("Inventory status", &self.window_rules_status, cx))
                    .child(info_panel("Safe editing", "Rule editing is intentionally routed through Config Studio's backup-first apply, reload, IPC verification and rollback pipeline. No unvalidated rule is applied directly.", cx))
                    .child(h_flex().gap_2()
                        .child(Button::new("rules-refresh").ghost().label("Refresh rules").on_click(cx.listener(|view, _, _, cx| view.refresh_window_rules(cx))))
                        .child(Button::new("rules-open-config").primary().label("Edit source in Config Studio").on_click(cx.listener(|view, _, _, cx| { view.page = Page::ConfigEditor; cx.notify(); }))))
                    .into_any_element(),
            Page::Keybinds => v_flex()
                .size_full()
                .gap_5()
                .p_6()
                .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Keybinds"))
                .child(info_panel("Current Hyprland config", &self.keybind_config_path, cx))
                .child(info_panel("Read-only bind inventory", &self.keybind_inventory, cx))
                .child(info_panel("Status", &self.keybind_status, cx))
                .child(info_panel("Hyprland config diagnostics", &self.keybind_validation, cx))
                .child(Button::new("refresh-keybind-inventory").ghost().label("Refresh config bindings").on_click(cx.listener(|view, _, _, cx| view.refresh_keybind_inventory(cx))))
                .child(info_panel("Editor / conflict detection", "Lua keybind parsing, conflict detection, preview and guarded apply/rollback are not yet implemented. This inventory only reads simple hyprlang bind directives.", cx)).into_any_element(),
            Page::Workspaces => v_flex()
                .size_full()
                .gap_5()
                .p_6()
                .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Workspaces"))
                .child(h_flex().gap_3()
                    .child(metric_card("WORKSPACES", self.snapshot.workspaces.map(|v| v.to_string()).unwrap_or_else(|| "—".to_owned()), "Read from Hyprland IPC", cx))
                    .child(metric_card("MONITORS", self.snapshot.monitors.map(|v| v.to_string()).unwrap_or_else(|| "—".to_owned()), "Detected display outputs", cx)))
                .child(v_flex().gap_2().children(self.snapshot.workspaces_inventory.iter().enumerate().map(|(index, workspace)| {
                    let workspace_id = workspace.id;
                    h_flex().items_center().justify_between().gap_3().p_3().rounded(px(10.)).bg(cx.theme().popover)
                        .child(v_flex().flex_1().gap_1()
                            .child(div().font_weight(FontWeight::SEMIBOLD).text_color(cx.theme().foreground).child(format!("Workspace {} · {}", workspace.id, workspace.name)))
                            .child(div().text_sm().text_color(cx.theme().muted_foreground).child(format!("{} · {} window(s)", workspace.monitor, workspace.windows))))
                        .child(Button::new(format!("switch-workspace-{index}")).ghost().label("Switch").on_click(cx.listener(move |view, _, _, cx| view.switch_to_workspace(workspace_id, cx))))
                })))
                .child(info_panel("Live workspace inventory", &self.snapshot.workspaces_summary, cx))
                .child(info_panel("Live monitor inventory", &self.snapshot.monitors_summary, cx))
                .child(info_panel("Workspace editor", "Live counts are real compositor data. Workspace creation and layout editing are not enabled in this migration milestone.", cx)).into_any_element(),
            Page::Settings => v_flex()
                .size_full()
                .gap_5()
                .p_6()
                .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Settings"))
                .child(info_panel("Application runtime", "HyprDesk uses GPUI Kit and its native GPU-rendered window runtime.", cx))
                .child(info_panel("Detected Linux providers", &provider_diagnostics(), cx))
                .child(info_panel("Hyprland session", "Session state is refreshed in a background task. Missing sessions and failed values are shown as unavailable.", cx))
                .child(info_panel("Runtime Hyprland options", "These allowlisted toggles apply immediately to the running session only. They do not rewrite your Hyprland configuration.", cx))
                .child(h_flex().gap_2()
                    .child(Button::new("hypr-animations-on").ghost().label("Animations on").on_click(cx.listener(|view, _, _, cx| view.set_hypr_option("animations:enabled", true, cx))))
                    .child(Button::new("hypr-animations-off").ghost().label("Animations off").on_click(cx.listener(|view, _, _, cx| view.set_hypr_option("animations:enabled", false, cx)))))
                .child(h_flex().gap_2()
                    .child(Button::new("hypr-blur-on").ghost().label("Blur on").on_click(cx.listener(|view, _, _, cx| view.set_hypr_option("decoration:blur:enabled", true, cx))))
                    .child(Button::new("hypr-blur-off").ghost().label("Blur off").on_click(cx.listener(|view, _, _, cx| view.set_hypr_option("decoration:blur:enabled", false, cx)))))
                .child(h_flex().gap_2()
                    .child(Button::new("hypr-shadow-on").ghost().label("Shadow on").on_click(cx.listener(|view, _, _, cx| view.set_hypr_option("decoration:shadow:enabled", true, cx))))
                    .child(Button::new("hypr-shadow-off").ghost().label("Shadow off").on_click(cx.listener(|view, _, _, cx| view.set_hypr_option("decoration:shadow:enabled", false, cx)))))
                .child(info_panel("Hyprland runtime result", &self.hypr_option_status, cx))
                .child(info_panel("System clock · timedatectl", "Read the active timezone and NTP synchronization state; NTP changes use the system service's existing authorization policy.", cx))
                .child(div().text_sm().text_color(cx.theme().muted_foreground).child(format!("Timezone: {} · {}", self.timezone, self.ntp_status)))
                .child(div().text_xs().text_color(cx.theme().muted_foreground).child(self.time_status.clone()))
                .child(h_flex().gap_2()
                    .child(Button::new("time-refresh").ghost().label("Refresh").on_click(cx.listener(|view, _, _, cx| view.refresh_time_settings(cx))))
                    .child(Button::new("ntp-enable").ghost().label("Enable NTP").on_click(cx.listener(|view, _, _, cx| view.set_ntp(true, cx))))
                    .child(Button::new("ntp-disable").ghost().label("Disable NTP").on_click(cx.listener(|view, _, _, cx| view.set_ntp(false, cx)))))
                .child(info_panel("Noctalia theme bridge", "Read active mode and palette from official Noctalia IPC. Mode changes are explicit and update both Noctalia and HyprDesk; this does not yet import all palette color tokens.", cx))
                .child(div().text_sm().text_color(cx.theme().muted_foreground).child(format!("Noctalia mode: {} · palette: {}", self.noctalia_mode, self.noctalia_palette)))
                .child(div().text_xs().text_color(cx.theme().muted_foreground).child(self.noctalia_status.clone()))
                .child(h_flex().gap_2()
                    .child(Button::new("noctalia-refresh-theme").ghost().label("Read Noctalia theme").on_click(cx.listener(|view, _, _, cx| view.refresh_noctalia_theme(cx))))
                    .child(Button::new("noctalia-dark").ghost().label("Sync dark").on_click(cx.listener(|view, _, _, cx| view.set_noctalia_mode("dark", cx))))
                    .child(Button::new("noctalia-light").ghost().label("Sync light").on_click(cx.listener(|view, _, _, cx| view.set_noctalia_mode("light", cx)))))
                .child(div().text_sm().text_color(cx.theme().muted_foreground).child(format!("Hyprland: {}", self.snapshot.version)))
                .child(div().text_sm().text_color(cx.theme().muted_foreground).child(format!("Theme preference: {}", theme_file().display()))).into_any_element(),
        }
    }
}

impl Render for HyprDesk {
    fn render(&mut self, _: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        let page_content = self.render_content(cx).into_any_element();
        let page_header = h_flex()
            .h(px(if self.page == Page::Home { 0. } else { 64. }))
            .px_6()
            .items_center()
            .justify_between()
            .border_1()
            .border_color(cx.theme().border)
            .child(
                v_flex()
                    .gap_0()
                    .child(
                        div()
                            .text_sm()
                            .font_weight(FontWeight::SEMIBOLD)
                            .text_color(cx.theme().foreground)
                            .child(if self.page == Page::Home {
                                String::new()
                            } else {
                                self.page.title().to_owned()
                            }),
                    )
                    .child(
                        div()
                            .text_xs()
                            .text_color(cx.theme().muted_foreground)
                            .child(if self.page == Page::Home {
                                String::new()
                            } else {
                                "Manage and inspect your desktop session".to_owned()
                            }),
                    ),
            )
            .child(
                Button::new("header-refresh")
                    .ghost()
                    .label("Refresh")
                    .on_click(cx.listener(|view, _, _, cx| view.refresh_now(cx))),
            );
        let main_panel = v_flex()
            .size_full()
            .flex_1()
            .min_w_0()
            .child(page_header)
            .child(div().flex_1().overflow_y_scrollbar().child(page_content));
        let layout = if self.standalone_page {
            main_panel.into_any_element()
        } else {
            h_flex()
                .flex_1()
                .child(self.render_sidebar(cx))
                .child(main_panel)
                .into_any_element()
        };
        v_flex().size_full().bg(cx.theme().background).child(layout)
    }
}

fn list_config_profiles() -> Vec<(String, PathBuf)> {
    let Some(home) = std::env::var_os("HOME").map(PathBuf::from) else {
        return Vec::new();
    };
    let directory = home.join(".config/hyprdesk/profiles");
    let Ok(files) = fs::read_dir(directory) else {
        return Vec::new();
    };
    let mut profiles = files
        .flatten()
        .filter_map(|file| {
            if !file.file_type().ok()?.is_file() {
                return None;
            }
            let path = file.path();
            let name = path.file_name()?.to_str()?.to_owned();
            name.ends_with(".profile")
                .then_some((name.trim_end_matches(".profile").to_owned(), path))
        })
        .collect::<Vec<_>>();
    profiles.sort_by(|left, right| left.0.cmp(&right.0));
    profiles
}

fn list_config_backups() -> Vec<(String, PathBuf)> {
    let mut backups = Vec::new();
    if let Ok(config) = ConfigFile::discover() {
        if let (Some(parent), Some(stem)) = (config.path.parent(), config.path.file_stem()) {
            let prefix = format!("{}.", stem.to_string_lossy());
            if let Ok(files) = fs::read_dir(parent) {
                backups.extend(files.flatten().filter_map(|file| {
                    if !file.file_type().ok()?.is_file() {
                        return None;
                    }
                    let path = file.path();
                    let name = path.file_name()?.to_str()?.to_owned();
                    (name.starts_with(&prefix) && name.contains(".backup-")).then_some((name, path))
                }));
            }
        }
    }
    if let Some(home) = std::env::var_os("HOME") {
        let directory = PathBuf::from(home).join(".config/hyprdesk/backups");
        if let Ok(files) = fs::read_dir(directory) {
            backups.extend(files.flatten().filter_map(|file| {
                if !file.file_type().ok()?.is_file() {
                    return None;
                }
                let path = file.path();
                let name = path.file_name()?.to_str()?.to_owned();
                name.starts_with("hyprdesk-config-").then_some((name, path))
            }));
        }
    }
    backups.sort_by(|left, right| right.0.cmp(&left.0));
    backups
}

fn launcher_favorites_path() -> Option<PathBuf> {
    std::env::var_os("HOME")
        .map(PathBuf::from)
        .map(|home| home.join(".config/hyprdesk/favorites.txt"))
}

fn read_launcher_favorites() -> Vec<String> {
    launcher_favorites_path()
        .and_then(|path| fs::read_to_string(path).ok())
        .map(|contents| {
            contents
                .lines()
                .map(str::trim)
                .filter(|name| !name.is_empty())
                .map(str::to_owned)
                .take(20)
                .collect()
        })
        .unwrap_or_default()
}

fn desktop_entry_info(content: &str) -> Option<(String, Vec<String>)> {
    let mut in_desktop_entry = false;
    let mut name = None;
    let mut entry_type = None;
    let mut categories = Vec::new();
    let mut hidden = false;
    for line in content.lines().map(str::trim) {
        if line.starts_with('[') && line.ends_with(']') {
            in_desktop_entry = line == "[Desktop Entry]";
            continue;
        }
        if !in_desktop_entry {
            continue;
        }
        if let Some(value) = line.strip_prefix("Name=") {
            name = Some(value.trim().to_owned());
        } else if let Some(value) = line.strip_prefix("Type=") {
            entry_type = Some(value.trim());
        } else if let Some(value) = line.strip_prefix("Categories=") {
            categories = value
                .split(';')
                .map(str::trim)
                .filter(|category| !category.is_empty())
                .map(str::to_owned)
                .collect();
        } else if line == "NoDisplay=true" || line == "Hidden=true" {
            hidden = true;
        }
    }
    if hidden || entry_type != Some("Application") {
        return None;
    }
    name.filter(|value| !value.is_empty())
        .map(|name| (name, categories))
}

fn format_inventory_lines(entries: &[String]) -> String {
    entries.join("\n")
}

fn window_rule_inventory(content: &str) -> String {
    let rules = content
        .lines()
        .enumerate()
        .filter(|(_, line)| {
            let trimmed = line.trim();
            !trimmed.starts_with('#')
                && (trimmed.starts_with("windowrule")
                    || trimmed.starts_with("windowrulev2")
                    || trimmed.contains("windowrule =")
                    || trimmed.contains("windowrulev2 ="))
        })
        .map(|(number, line)| format!("{:>5}  {}", number + 1, line))
        .collect::<Vec<_>>();
    if rules.is_empty() {
        "No literal window-rule directives found. Lua-generated/dynamic rules require parser-aware inspection.".to_owned()
    } else {
        rules.join("\n")
    }
}

fn read_desktop_entries() -> Vec<(String, PathBuf, Vec<String>)> {
    let mut entries = std::collections::BTreeMap::<String, (PathBuf, Vec<String>)>::new();
    let mut directories = vec![PathBuf::from("/usr/share/applications")];
    if let Some(home) = std::env::var_os("HOME") {
        directories.push(PathBuf::from(home).join(".local/share/applications"));
    }
    for directory in directories {
        let Ok(files) = fs::read_dir(directory) else {
            continue;
        };
        for file in files.flatten() {
            let path = file.path();
            if path.extension().and_then(|value| value.to_str()) != Some("desktop") {
                continue;
            }
            let Ok(content) = fs::read_to_string(&path) else {
                continue;
            };
            let Some((name, categories)) = desktop_entry_info(&content) else {
                continue;
            };
            entries.entry(name).or_insert((path, categories));
        }
    }
    entries
        .into_iter()
        .map(|(name, (path, categories))| (name, path, categories))
        .collect()
}

#[cfg(test)]
mod desktop_entry_tests {
    use super::{format_inventory_lines, window_rule_inventory};

    #[test]
    fn inventory_rows_render_as_actual_separate_lines() {
        let rendered = format_inventory_lines(&["Headphones".to_owned(), "Keyboard".to_owned()]);
        assert_eq!(rendered.lines().count(), 2);
        assert_eq!(rendered, "Headphones\nKeyboard");
    }

    #[test]
    fn window_rule_inventory_reports_source_lines_and_ignores_comments() {
        let config = "# windowrule = ignore\nwindowrule = float, class:dialog\nwindowrulev2 = opacity 0.9, title:terminal";
        let result = window_rule_inventory(config);
        assert!(result.contains("2  windowrule = float, class:dialog"));
        assert!(result.contains("3  windowrulev2 = opacity"));
        assert!(!result.contains("ignore"));
    }

    #[test]
    fn window_rule_inventory_reports_empty_or_dynamic_configs_honestly() {
        assert!(
            window_rule_inventory("exec = lua-generated-rules").contains("Lua-generated/dynamic")
        );
    }
    use super::desktop_entry_info;

    #[test]
    fn launcher_only_includes_visible_application_entries() {
        let desktop = "[Desktop Entry]\nType=Application\nName=Terminal\nExec=kitty\n";
        assert_eq!(
            desktop_entry_info(desktop),
            Some(("Terminal".to_owned(), Vec::new()))
        );
        assert_eq!(
            desktop_entry_info("[Desktop Entry]\nType=Link\nName=Website\n"),
            None
        );
        assert_eq!(
            desktop_entry_info("[Desktop Entry]\nType=Application\nName=Hidden\nNoDisplay=true\n"),
            None
        );
    }

    #[test]
    fn launcher_parses_category_list_from_application_group() {
        let desktop =
            "[Desktop Entry]\nType=Application\nName=Browser\nCategories=Network;WebBrowser;\n";
        assert_eq!(
            desktop_entry_info(desktop),
            Some((
                "Browser".to_owned(),
                vec!["Network".to_owned(), "WebBrowser".to_owned()]
            ))
        );
    }

    #[test]
    fn launcher_ignores_names_outside_desktop_entry_group() {
        let desktop =
            "[Desktop Action New]\nName=Action\n[Desktop Entry]\nType=Application\nName=Main App\n";
        assert_eq!(
            desktop_entry_info(desktop),
            Some(("Main App".to_owned(), Vec::new()))
        );
    }
}

fn provider_diagnostics() -> String {
    let providers = discover_provider_capabilities();
    let status = |available: bool| if available { "Detected" } else { "Not found" };
    [
        format!(
            "NetworkManager CLI (nmcli): {}",
            status(providers.network_manager_cli)
        ),
        format!("BlueZ CLI (bluetoothctl): {}", status(providers.bluez_cli)),
        format!("PipeWire CLI (wpctl): {}", status(providers.pipewire_cli)),
        format!(
            "PulseAudio CLI (pactl): {}",
            status(providers.pulse_audio_cli)
        ),
        format!(
            "MPRIS control (playerctl): {}",
            status(providers.mpris_player_cli)
        ),
        format!("UPower CLI: {}", status(providers.upower_cli)),
        format!("systemd CLI (systemctl): {}", status(providers.systemd_cli)),
        format!(
            "Brightness control (brightnessctl): {}",
            status(providers.brightness_cli)
        ),
        format!(
            "System D-Bus socket: {}",
            status(providers.system_bus_socket)
        ),
        format!("User D-Bus session: {}", status(providers.user_bus_socket)),
    ]
    .join("\n")
}

fn main() {
    let light_theme = load_light_theme();
    gpui_kit::application()
        .with_assets(gpui_kit::assets::Assets)
        .run(move |cx| {
            gpui_kit::init(cx);
            if let Err(error) = ThemeRegistry::global_mut(cx)
                .load_themes_from_str(include_str!("../themes/hyprdesk-reference.json"))
            {
                eprintln!("Could not load HyprDesk reference theme: {error}");
            } else {
                let registry = ThemeRegistry::global(cx);
                let light = registry.themes().get("HyprDesk Light").cloned();
                let dark = registry.themes().get("HyprDesk Dark").cloned();
                if let (Some(light), Some(dark)) = (light, dark) {
                    let theme = Theme::global_mut(cx);
                    theme.light_theme = light;
                    theme.dark_theme = dark;
                }
            }
            Theme::change(
                if light_theme {
                    ThemeMode::Light
                } else {
                    ThemeMode::Dark
                },
                None,
                cx,
            );

            let window_options = WindowOptions {
                window_bounds: Some(WindowBounds::centered(None, size(px(1440.), px(900.)), cx)),
                titlebar: None,
                window_decorations: Some(WindowDecorations::Client),
                window_min_size: Some(size(px(900.), px(640.))),
                ..Default::default()
            };

            gpui_kit::open_window(window_options, cx, move |window, cx| {
                window.activate_window();
                window.set_window_title("HyprDesk");
                cx.new(move |cx| HyprDesk::new(window, cx, light_theme))
            })
            .detach_and_log_err(cx);
        });
}
