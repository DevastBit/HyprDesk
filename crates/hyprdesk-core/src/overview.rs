//! Read-only providers behind the Home overview.
//!
//! Every reader returns `None` (or an error) when the underlying source is
//! missing or unreadable. Nothing here invents a fallback number, and every
//! external command is bounded by a timeout so a hung daemon cannot stall a
//! sampling thread forever.

use std::{
    fs,
    io::Read,
    path::Path,
    process::{Command, Stdio},
    thread,
    time::{Duration, Instant},
};

const COMMAND_TIMEOUT: Duration = Duration::from_secs(4);

/// Run a command without a shell and return `(exit code, stdout)`.
/// The child is killed when it outlives `timeout`.
fn run_bounded(program: &str, args: &[&str], timeout: Duration) -> Option<(i32, String)> {
    let mut child = Command::new(program)
        .args(args)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .ok()?;
    let mut stdout = child.stdout.take()?;
    let reader = thread::spawn(move || {
        let mut text = String::new();
        let _ = stdout.read_to_string(&mut text);
        text
    });
    let started = Instant::now();
    let status = loop {
        match child.try_wait() {
            Ok(Some(status)) => break status,
            Ok(None) if started.elapsed() < timeout => thread::sleep(Duration::from_millis(15)),
            _ => {
                let _ = child.kill();
                let _ = child.wait();
                return None;
            }
        }
    };
    Some((status.code()?, reader.join().ok()?))
}

/// Mean current frequency of all cores that expose cpufreq, in GHz.
pub fn read_cpu_frequency_ghz() -> Option<f32> {
    let values: Vec<f64> = fs::read_dir("/sys/devices/system/cpu")
        .ok()?
        .flatten()
        .filter_map(|entry| {
            fs::read_to_string(entry.path().join("cpufreq/scaling_cur_freq"))
                .ok()?
                .trim()
                .parse::<f64>()
                .ok()
        })
        .collect();
    (!values.is_empty())
        .then(|| (values.iter().sum::<f64>() / values.len() as f64 / 1_000_000.0) as f32)
}

/// Battery health: present full capacity relative to the factory design.
pub fn read_battery_health() -> Option<u8> {
    for entry in fs::read_dir("/sys/class/power_supply").ok()?.flatten() {
        let path = entry.path();
        if fs::read_to_string(path.join("type"))
            .map(|kind| kind.trim() != "Battery")
            .unwrap_or(true)
        {
            continue;
        }
        // Peripheral batteries (mice, headsets) report scope "Device".
        if fs::read_to_string(path.join("scope")).is_ok_and(|scope| scope.trim() == "Device") {
            continue;
        }
        let read = |field: &str| {
            fs::read_to_string(path.join(field))
                .ok()?
                .trim()
                .parse::<u64>()
                .ok()
        };
        let full = read("energy_full").or_else(|| read("charge_full"));
        let design = read("energy_full_design").or_else(|| read("charge_full_design"));
        if let (Some(full), Some(design)) = (full, design)
            && design > 0
        {
            return Some((full as f64 / design as f64 * 100.0).round().min(100.0) as u8);
        }
    }
    None
}

/// Wall-clock values in the user's time zone, as reported by `date`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LocalTime {
    pub hour: u8,
    pub date_label: String,
}

fn parse_local_time(output: &str) -> Option<LocalTime> {
    let (hour, label) = output.trim().split_once('|')?;
    let hour: u8 = hour.parse().ok()?;
    (hour < 24 && !label.is_empty()).then(|| LocalTime {
        hour,
        date_label: label.to_owned(),
    })
}

pub fn read_local_time() -> Option<LocalTime> {
    let (code, output) = run_bounded("date", &["+%H|%A, %-d %B"], COMMAND_TIMEOUT)?;
    (code == 0).then(|| parse_local_time(&output)).flatten()
}

/// `checkupdates` exits 0 with one line per update and 2 when there are none.
fn parse_updates(code: i32, output: &str) -> Option<usize> {
    match code {
        0 => Some(
            output
                .lines()
                .filter(|line| !line.trim().is_empty())
                .count(),
        ),
        2 => Some(0),
        _ => None,
    }
}

/// Pending repository updates, if `checkupdates` (pacman-contrib) exists.
pub fn read_pending_updates() -> Option<usize> {
    let (code, output) = run_bounded("checkupdates", &["--nocolor"], Duration::from_secs(90))?;
    parse_updates(code, &output)
}

/// Whether one of the common firewall services is running. `None` when
/// systemd cannot be queried. Rules loaded by other means are not detected.
pub fn read_firewall_service_active() -> Option<bool> {
    let (_, output) = run_bounded(
        "systemctl",
        &["is-active", "ufw", "firewalld", "nftables"],
        COMMAND_TIMEOUT,
    )?;
    parse_firewall(&output)
}

fn parse_firewall(output: &str) -> Option<bool> {
    let states: Vec<&str> = output.lines().map(str::trim).collect();
    let known = ["active", "inactive", "failed", "activating", "deactivating"];
    states
        .iter()
        .any(|state| known.contains(state))
        .then(|| states.contains(&"active"))
}

/// The current MPRIS track, split into fields for a Now Playing card.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct NowPlaying {
    pub title: String,
    pub artist: String,
    pub playing: bool,
}

const FIELD_SEPARATOR: char = '\u{1f}';

fn parse_now_playing(output: &str) -> Option<NowPlaying> {
    let mut fields = output.trim_end_matches('\n').split(FIELD_SEPARATOR);
    let status = fields.next()?;
    let title = fields.next()?.trim().to_owned();
    let artist = fields.next()?.trim().to_owned();
    if title.is_empty() && artist.is_empty() {
        return None;
    }
    Some(NowPlaying {
        title,
        artist,
        playing: status == "Playing",
    })
}

/// `None` when playerctl is missing or no player exposes a track.
pub fn read_now_playing() -> Option<NowPlaying> {
    let format =
        format!("{{{{status}}}}{FIELD_SEPARATOR}{{{{title}}}}{FIELD_SEPARATOR}{{{{artist}}}}");
    let (code, output) = run_bounded(
        "playerctl",
        &["metadata", "--format", &format],
        COMMAND_TIMEOUT,
    )?;
    (code == 0).then(|| parse_now_playing(&output)).flatten()
}

fn command_in_path(name: &str) -> bool {
    std::env::var_os("PATH").is_some_and(|path| {
        std::env::split_paths(&path).any(|directory| Path::new(&directory).join(name).is_file())
    })
}

/// Night light is driven through Noctalia, which offers no state query.
pub fn night_light_available() -> bool {
    command_in_path("noctalia")
}

/// Toggle Noctalia's night light. The resulting state cannot be read back.
pub fn toggle_night_light() -> Result<(), String> {
    match run_bounded("noctalia", &["msg", "nightlight-toggle"], COMMAND_TIMEOUT) {
        Some((0, _)) => Ok(()),
        Some((code, _)) => Err(format!("Noctalia night light toggle exited with {code}")),
        None => Err("Noctalia did not answer the night light toggle".to_owned()),
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PowerAction {
    Lock,
    Suspend,
    Reboot,
    PowerOff,
}

/// Ask logind/systemd to perform a session power action. Authorization stays
/// with polkit.
pub fn run_power_action(action: PowerAction) -> Result<(), String> {
    let (program, argument) = match action {
        PowerAction::Lock => ("loginctl", "lock-session"),
        PowerAction::Suspend => ("systemctl", "suspend"),
        PowerAction::Reboot => ("systemctl", "reboot"),
        PowerAction::PowerOff => ("systemctl", "poweroff"),
    };
    match run_bounded(program, &[argument], Duration::from_secs(20)) {
        Some((0, _)) => Ok(()),
        Some((code, _)) => Err(format!("{program} {argument} exited with {code}")),
        None => Err(format!("{program} {argument} could not be completed")),
    }
}

/// A monitor in Hyprland's logical coordinate space.
#[derive(Debug, Clone, PartialEq)]
pub struct MonitorArea {
    pub name: String,
    pub x: f32,
    pub y: f32,
    pub width: f32,
    pub height: f32,
}

/// A window's placement, from `hyprctl -j clients`.
#[derive(Debug, Clone, PartialEq)]
pub struct ClientArea {
    pub workspace: i64,
    pub class: String,
    pub x: f32,
    pub y: f32,
    pub width: f32,
    pub height: f32,
}

/// Parse `hyprctl -j monitors` into logical rectangles.
pub fn monitor_areas(monitors: &serde_json::Value) -> Vec<MonitorArea> {
    let Some(monitors) = monitors.as_array() else {
        return Vec::new();
    };
    monitors
        .iter()
        .filter_map(|monitor| {
            let number = |key: &str| monitor.get(key)?.as_f64().map(|value| value as f32);
            let scale = number("scale").filter(|scale| *scale > 0.)?;
            let (mut width, mut height) = (number("width")? / scale, number("height")? / scale);
            // Odd transforms are 90° and 270° rotations.
            if number("transform").unwrap_or(0.) as i32 % 2 == 1 {
                std::mem::swap(&mut width, &mut height);
            }
            (width > 0. && height > 0.).then(|| MonitorArea {
                name: monitor
                    .get("name")
                    .and_then(|value| value.as_str())
                    .unwrap_or_default()
                    .to_owned(),
                x: number("x").unwrap_or(0.),
                y: number("y").unwrap_or(0.),
                width,
                height,
            })
        })
        .collect()
}

/// The workspace shown on the focused monitor.
pub fn active_workspace(monitors: &serde_json::Value) -> Option<i64> {
    monitors
        .as_array()?
        .iter()
        .find(|monitor| monitor.get("focused").and_then(|value| value.as_bool()) == Some(true))?
        .get("activeWorkspace")?
        .get("id")?
        .as_i64()
}

pub fn client_areas(clients: &serde_json::Value) -> Vec<ClientArea> {
    let Some(clients) = clients.as_array() else {
        return Vec::new();
    };
    clients
        .iter()
        .filter_map(|client| {
            let pair = |key: &str| {
                let values = client.get(key)?.as_array()?;
                Some((
                    values.first()?.as_f64()? as f32,
                    values.get(1)?.as_f64()? as f32,
                ))
            };
            let (x, y) = pair("at")?;
            let (width, height) = pair("size")?;
            Some(ClientArea {
                workspace: client.get("workspace")?.get("id")?.as_i64()?,
                class: client
                    .get("class")
                    .and_then(|value| value.as_str())
                    .unwrap_or("app")
                    .to_owned(),
                x,
                y,
                width,
                height,
            })
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn updates_distinguish_none_from_failure() {
        assert_eq!(parse_updates(0, "a 1 -> 2\nb 1 -> 2\n"), Some(2));
        assert_eq!(parse_updates(2, ""), Some(0));
        assert_eq!(parse_updates(1, ""), None);
    }

    #[test]
    fn firewall_is_unknown_without_systemd_states() {
        assert_eq!(parse_firewall("inactive\nactive\ninactive\n"), Some(true));
        assert_eq!(
            parse_firewall("inactive\ninactive\ninactive\n"),
            Some(false)
        );
        assert_eq!(parse_firewall(""), None);
    }

    #[test]
    fn now_playing_requires_a_title_or_artist() {
        let track = parse_now_playing("Playing\u{1f}Song\u{1f}Band\n").unwrap();
        assert!(track.playing);
        assert_eq!(track.artist, "Band");
        assert!(parse_now_playing("Stopped\u{1f}\u{1f}\n").is_none());
    }

    #[test]
    fn local_time_rejects_invalid_hours() {
        assert_eq!(
            parse_local_time("09|Monday, 21 December\n").unwrap().hour,
            9
        );
        assert!(parse_local_time("31|x").is_none());
    }

    #[test]
    fn bounded_command_is_killed_after_timeout() {
        let started = Instant::now();
        assert!(run_bounded("sleep", &["5"], Duration::from_millis(100)).is_none());
        assert!(started.elapsed() < Duration::from_secs(3));
    }

    #[test]
    fn monitor_geometry_is_logical_and_follows_rotation() {
        let monitors = serde_json::json!([
            {"name": "DP-1", "x": 0, "y": 0, "width": 3840, "height": 2160, "scale": 2.0,
             "transform": 1, "focused": true, "activeWorkspace": {"id": 3}}
        ]);
        let area = &monitor_areas(&monitors)[0];
        assert_eq!((area.width, area.height), (1080.0, 1920.0));
        assert_eq!(active_workspace(&monitors), Some(3));
    }

    #[test]
    fn clients_without_geometry_are_skipped() {
        let clients = serde_json::json!([
            {"class": "kitty", "at": [10, 20], "size": [300, 200], "workspace": {"id": 1}},
            {"class": "broken", "workspace": {"id": 1}}
        ]);
        let areas = client_areas(&clients);
        assert_eq!(areas.len(), 1);
        assert_eq!(areas[0].width, 300.0);
    }
}
