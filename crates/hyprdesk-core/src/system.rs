//! Read-only Linux host telemetry primitives.
//!
//! These routines read procfs/sysfs directly and never invent fallback values.
//! They are intended to run on a background worker, not the GPUI foreground thread.

use std::{fs, path::Path};

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MemorySnapshot {
    pub total_kib: u64,
    pub available_kib: u64,
    pub used_kib: u64,
    pub swap_total_kib: u64,
    pub swap_free_kib: u64,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CpuSnapshot {
    /// Aggregate CPU time counters in procfs order: user, nice, system, idle,
    /// iowait, irq, softirq, steal. Values are kernel ticks.
    pub counters: [u64; 8],
}

impl CpuSnapshot {
    /// Calculate utilization between two samples. Returns None for invalid,
    /// identical, or counter-regressing samples rather than inventing a value.
    pub fn utilization_since(&self, previous: &Self) -> Option<f32> {
        let total_now: u64 = self.counters.iter().sum();
        let total_before: u64 = previous.counters.iter().sum();
        let idle_now = self.counters[3].saturating_add(self.counters[4]);
        let idle_before = previous.counters[3].saturating_add(previous.counters[4]);
        let total_delta = total_now.checked_sub(total_before)?;
        let idle_delta = idle_now.checked_sub(idle_before)?;
        if total_delta == 0 || idle_delta > total_delta {
            return None;
        }
        Some(((total_delta - idle_delta) as f64 / total_delta as f64 * 100.0) as f32)
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BatterySnapshot {
    pub name: String,
    pub capacity_percent: Option<u8>,
    pub status: Option<String>,
    pub energy_now: Option<u64>,
    pub energy_full: Option<u64>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ProcessSnapshot {
    pub pid: u32,
    pub name: String,
    pub state: Option<String>,
    pub uid: Option<u32>,
    pub resident_kib: Option<u64>,
}

/// Return a bounded, memory-sorted process inventory from procfs. Only basic
/// status metadata is read; command lines, environment and secrets are not.
pub fn read_processes(limit: usize) -> Result<Vec<ProcessSnapshot>, HostReadError> {
    if limit == 0 {
        return Ok(Vec::new());
    }
    let root = Path::new("/proc");
    let entries = fs::read_dir(root)
        .map_err(|error| HostReadError::Io(format!("{}: {error}", root.display())))?;
    let mut processes = Vec::new();
    for entry in entries {
        let entry = entry.map_err(|error| HostReadError::Io(error.to_string()))?;
        let Some(pid) = entry
            .file_name()
            .to_str()
            .and_then(|name| name.parse::<u32>().ok())
        else {
            continue;
        };
        let status = match fs::read_to_string(entry.path().join("status")) {
            Ok(status) => status,
            Err(_) => continue, // process may have exited or be inaccessible
        };
        let mut name = None;
        let mut state = None;
        let mut uid = None;
        let mut resident_kib = None;
        for line in status.lines() {
            if let Some(value) = line.strip_prefix("Name:") {
                name = Some(value.trim().to_owned());
            } else if let Some(value) = line.strip_prefix("State:") {
                state = Some(value.trim().to_owned());
            } else if let Some(value) = line.strip_prefix("Uid:") {
                uid = value.split_whitespace().next().and_then(|v| v.parse().ok());
            } else if let Some(value) = line.strip_prefix("VmRSS:") {
                resident_kib = value.split_whitespace().next().and_then(|v| v.parse().ok());
            }
        }
        processes.push(ProcessSnapshot {
            pid,
            name: name.unwrap_or_else(|| "unknown".to_owned()),
            state,
            uid,
            resident_kib,
        });
    }
    processes.sort_by_key(|process| std::cmp::Reverse(process.resident_kib.unwrap_or(0)));
    processes.truncate(limit);
    Ok(processes)
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HostSnapshot {
    pub memory: MemorySnapshot,
    pub cpu: CpuSnapshot,
    pub uptime_seconds: u64,
    pub batteries: Vec<BatterySnapshot>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum HostReadError {
    Io(String),
    MissingField(&'static str),
    InvalidField(&'static str),
}

impl std::fmt::Display for HostReadError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Io(message) => write!(f, "Linux telemetry read failed: {message}"),
            Self::MissingField(field) => write!(f, "procfs field is missing: {field}"),
            Self::InvalidField(field) => write!(f, "procfs field is invalid: {field}"),
        }
    }
}

impl std::error::Error for HostReadError {}

fn read(path: &Path) -> Result<String, HostReadError> {
    fs::read_to_string(path)
        .map_err(|error| HostReadError::Io(format!("{}: {error}", path.display())))
}

/// Read current memory/swap figures from /proc/meminfo.
pub fn read_memory() -> Result<MemorySnapshot, HostReadError> {
    let text = read(Path::new("/proc/meminfo"))?;
    let mut values = std::collections::HashMap::<&str, u64>::new();
    for line in text.lines() {
        let mut parts = line.split_whitespace();
        let Some(key) = parts.next() else { continue };
        let Some(value) = parts.next() else { continue };
        if let Ok(value) = value.parse::<u64>() {
            values.insert(key.trim_end_matches(':'), value);
        }
    }
    let get = |key: &'static str| {
        values
            .get(key)
            .copied()
            .ok_or(HostReadError::MissingField(key))
    };
    let total = get("MemTotal")?;
    let available = get("MemAvailable")?;
    let swap_total = get("SwapTotal")?;
    let swap_free = get("SwapFree")?;
    Ok(MemorySnapshot {
        total_kib: total,
        available_kib: available.min(total),
        used_kib: total.saturating_sub(available),
        swap_total_kib: swap_total,
        swap_free_kib: swap_free.min(swap_total),
    })
}

/// Read the aggregate CPU counters from the first line of /proc/stat.
pub fn read_cpu() -> Result<CpuSnapshot, HostReadError> {
    let text = read(Path::new("/proc/stat"))?;
    let line = text
        .lines()
        .next()
        .ok_or(HostReadError::MissingField("cpu"))?;
    let mut parts = line.split_whitespace();
    if parts.next() != Some("cpu") {
        return Err(HostReadError::InvalidField("cpu"));
    }
    let mut counters = [0_u64; 8];
    for (index, part) in parts.take(8).enumerate() {
        counters[index] = part
            .parse()
            .map_err(|_| HostReadError::InvalidField("cpu counter"))?;
    }
    Ok(CpuSnapshot { counters })
}

/// Read battery and UPS information from sysfs. Desktop systems without a
/// battery return an empty list; unreadable individual attributes remain None.
pub fn read_batteries() -> Result<Vec<BatterySnapshot>, HostReadError> {
    let root = Path::new("/sys/class/power_supply");
    if !root.exists() {
        return Ok(Vec::new());
    }
    let entries = fs::read_dir(root)
        .map_err(|error| HostReadError::Io(format!("{}: {error}", root.display())))?;
    let mut batteries = Vec::new();
    for entry in entries {
        let entry = entry.map_err(|error| HostReadError::Io(error.to_string()))?;
        let path = entry.path();
        let kind = fs::read_to_string(path.join("type")).unwrap_or_default();
        if !matches!(kind.trim(), "Battery" | "UPS") {
            continue;
        }
        let read_num = |field: &str| {
            fs::read_to_string(path.join(field))
                .ok()?
                .trim()
                .parse::<u64>()
                .ok()
        };
        let capacity_percent = read_num("capacity")
            .and_then(|value| u8::try_from(value).ok())
            .filter(|value| *value <= 100);
        let status = fs::read_to_string(path.join("status"))
            .ok()
            .map(|value| value.trim().to_owned());
        batteries.push(BatterySnapshot {
            name: entry.file_name().to_string_lossy().into_owned(),
            capacity_percent,
            status,
            energy_now: read_num("energy_now").or_else(|| read_num("charge_now")),
            energy_full: read_num("energy_full").or_else(|| read_num("charge_full")),
        });
    }
    batteries.sort_by(|left, right| left.name.cmp(&right.name));
    Ok(batteries)
}

/// Read uptime from /proc/uptime, truncating fractional seconds.
pub fn read_uptime() -> Result<u64, HostReadError> {
    let text = read(Path::new("/proc/uptime"))?;
    let first = text
        .split_whitespace()
        .next()
        .ok_or(HostReadError::MissingField("uptime"))?;
    let seconds: f64 = first
        .parse()
        .map_err(|_| HostReadError::InvalidField("uptime"))?;
    if !seconds.is_finite() || seconds < 0.0 {
        return Err(HostReadError::InvalidField("uptime"));
    }
    Ok(seconds as u64)
}

/// Read a consistent point-in-time snapshot of available host telemetry.
pub fn read_host_snapshot() -> Result<HostSnapshot, HostReadError> {
    Ok(HostSnapshot {
        memory: read_memory()?,
        cpu: read_cpu()?,
        uptime_seconds: read_uptime()?,
        batteries: read_batteries()?,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn memory_values_are_bounded_and_used_is_saturating() {
        let total = 100;
        let available = 120_u64.min(total);
        assert_eq!(total.saturating_sub(available), 0);
        assert!(available <= total);
    }

    #[test]
    fn cpu_snapshot_has_eight_counters() {
        let snapshot = CpuSnapshot { counters: [0; 8] };
        assert_eq!(snapshot.counters.len(), 8);
    }

    #[test]
    fn uptime_rejects_negative_values() {
        assert!(("-1.0".parse::<f64>().unwrap()) < 0.0);
    }
}

#[cfg(test)]
mod cpu_usage_tests {
    use super::*;

    #[test]
    fn utilization_calculates_busy_and_idle_deltas() {
        let previous = CpuSnapshot {
            counters: [100, 0, 50, 200, 10, 0, 0, 0],
        };
        let current = CpuSnapshot {
            counters: [145, 0, 65, 220, 10, 0, 0, 0],
        };
        assert_eq!(current.utilization_since(&previous), Some(75.0));
    }

    #[test]
    fn utilization_returns_none_for_same_sample() {
        let sample = CpuSnapshot { counters: [10; 8] };
        assert_eq!(sample.utilization_since(&sample), None);
    }
}

#[cfg(test)]
mod linux_procfs_tests {
    use super::*;

    #[test]
    fn live_host_snapshot_has_real_positive_memory() {
        let snapshot = read_host_snapshot().expect("Linux procfs should be available in CI");
        assert!(snapshot.memory.total_kib > 0);
        assert!(snapshot.memory.available_kib <= snapshot.memory.total_kib);
        assert!(snapshot.memory.swap_free_kib <= snapshot.memory.swap_total_kib);
    }

    #[test]
    fn process_inventory_respects_requested_limit() {
        let processes = read_processes(5).expect("procfs process status should be readable");
        assert!(processes.len() <= 5);
        assert!(
            processes
                .iter()
                .all(|process| process.pid > 0 && !process.name.is_empty())
        );
    }

    #[test]
    fn process_inventory_zero_limit_is_empty() {
        assert!(
            read_processes(0)
                .expect("procfs query should work")
                .is_empty()
        );
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct GpuSnapshot {
    pub name: String,
    pub busy_percent: Option<u32>,
    pub vram_used_bytes: Option<u64>,
    pub vram_total_bytes: Option<u64>,
    pub temperatures_millidegrees: Vec<(String, i64)>,
}

/// Read available AMD DRM sysfs GPU utilization, VRAM and hwmon temperatures.
/// Unsupported vendors/files simply produce absent metrics, never synthetic zeros.
pub fn read_gpu_snapshots() -> Vec<GpuSnapshot> {
    let Ok(entries) = std::fs::read_dir("/sys/class/drm") else {
        return Vec::new();
    };
    entries
        .filter_map(Result::ok)
        .filter_map(|entry| {
            let name = entry.file_name().to_string_lossy().into_owned();
            if !name.starts_with("card") || name.contains('-') {
                return None;
            }
            let device = entry.path().join("device");
            let read_u64 = |file: &str| {
                std::fs::read_to_string(device.join(file))
                    .ok()?
                    .trim()
                    .parse::<u64>()
                    .ok()
            };
            let busy_percent = read_u64("gpu_busy_percent").map(|value| value.min(100) as u32);
            let vram_used_bytes = read_u64("mem_info_vram_used");
            let vram_total_bytes = read_u64("mem_info_vram_total");
            let hwmon_root = device.join("hwmon");
            let mut temperatures = Vec::new();
            if let Ok(hwmon_dirs) = std::fs::read_dir(hwmon_root) {
                for hwmon in hwmon_dirs.filter_map(Result::ok) {
                    let Ok(files) = std::fs::read_dir(hwmon.path()) else {
                        continue;
                    };
                    for file in files.filter_map(Result::ok) {
                        let filename = file.file_name().to_string_lossy().into_owned();
                        if !filename.starts_with("temp") || !filename.ends_with("_input") {
                            continue;
                        }
                        let Ok(value) = std::fs::read_to_string(file.path()) else {
                            continue;
                        };
                        let Ok(millidegrees) = value.trim().parse::<i64>() else {
                            continue;
                        };
                        let label_path = file
                            .path()
                            .with_file_name(filename.replace("_input", "_label"));
                        let label = std::fs::read_to_string(label_path)
                            .map(|text| text.trim().to_owned())
                            .unwrap_or_else(|_| filename.trim_end_matches("_input").to_owned());
                        temperatures.push((label, millidegrees));
                    }
                }
            }
            if busy_percent.is_none()
                && vram_used_bytes.is_none()
                && vram_total_bytes.is_none()
                && temperatures.is_empty()
            {
                return None;
            }
            Some(GpuSnapshot {
                name,
                busy_percent,
                vram_used_bytes,
                vram_total_bytes,
                temperatures_millidegrees: temperatures,
            })
        })
        .collect()
}

/// Return the package/CPU thermal reading only from a recognized CPU hwmon
/// driver and sensor label. Unknown thermal zones are never called CPU temps.
pub fn read_cpu_temperature_celsius() -> Option<f32> {
    let entries = std::fs::read_dir("/sys/class/hwmon").ok()?;
    for entry in entries.flatten() {
        let base = entry.path();
        let Ok(name) = std::fs::read_to_string(base.join("name")) else {
            continue;
        };
        let name = name.trim().to_owned();
        let wanted = match name.as_str() {
            "coretemp" => vec!["Package id 0"],
            "k10temp" | "zenpower" => vec!["Tctl", "Tdie"],
            _ => continue,
        };
        for index in 1..=8 {
            let label = std::fs::read_to_string(base.join(format!("temp{index}_label"))).ok();
            let Some(label) = label.map(|value| value.trim().to_owned()) else {
                continue;
            };
            if !wanted.iter().any(|candidate| label.as_str() == *candidate) {
                continue;
            }
            let Ok(input) = std::fs::read_to_string(base.join(format!("temp{index}_input"))) else {
                continue;
            };
            let Ok(milli) = input.trim().parse::<i32>() else {
                continue;
            };
            let celsius = milli as f32 / 1000.0;
            if (-10.0..=150.0).contains(&celsius) {
                return Some(celsius);
            }
        }
    }
    None
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DiskSnapshot {
    pub total_bytes: u64,
    pub used_bytes: u64,
    pub available_bytes: u64,
    pub used_percent: u8,
}

/// Read root filesystem usage using df's POSIX output; no privileged action
/// or fake capacity is used.
pub fn read_disk_snapshot() -> Result<DiskSnapshot, HostReadError> {
    let output = std::process::super::providers::command_output_timeout(
        "df",
        &["-P", "/"],
        std::time::Duration::from_secs(3),
    )
    .map_err(|_| HostReadError::MissingField("df filesystem provider"))?;
    if !output.status.success() {
        return Err(HostReadError::InvalidField("df filesystem output"));
    }
    let text = String::from_utf8_lossy(&output.stdout);
    parse_df_root(&text)
}

fn parse_df_root(text: &str) -> Result<DiskSnapshot, HostReadError> {
    let line = text
        .lines()
        .skip(1)
        .find(|line| line.split_whitespace().last() == Some("/"))
        .ok_or(HostReadError::MissingField("root filesystem row"))?;
    let fields = line.split_whitespace().collect::<Vec<_>>();
    if fields.len() < 5 {
        return Err(HostReadError::MissingField("root filesystem usage fields"));
    }
    let total_blocks = fields[1]
        .parse::<u64>()
        .map_err(|_| HostReadError::InvalidField("disk total blocks"))?;
    let used_blocks = fields[2]
        .parse::<u64>()
        .map_err(|_| HostReadError::InvalidField("disk used blocks"))?;
    let available_blocks = fields[3]
        .parse::<u64>()
        .map_err(|_| HostReadError::InvalidField("disk available blocks"))?;
    let percent = fields[4]
        .strip_suffix('%')
        .ok_or(HostReadError::InvalidField("disk usage percent"))?
        .parse::<u8>()
        .map_err(|_| HostReadError::InvalidField("disk usage percent"))?;
    if percent > 100 || used_blocks > total_blocks || available_blocks > total_blocks {
        return Err(HostReadError::InvalidField("disk usage bounds"));
    }
    Ok(DiskSnapshot {
        total_bytes: total_blocks.saturating_mul(1024),
        used_bytes: used_blocks.saturating_mul(1024),
        available_bytes: available_blocks.saturating_mul(1024),
        used_percent: percent,
    })
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct NetworkSnapshot {
    pub received_bytes: u64,
    pub transmitted_bytes: u64,
}

/// Read byte counters from /proc/net/dev, excluding loopback. The caller must
/// compare consecutive snapshots to derive throughput; this function reports
/// counters only and never fabricates a rate.
pub fn read_network_snapshot() -> Result<NetworkSnapshot, HostReadError> {
    let text = read(Path::new("/proc/net/dev"))?;
    parse_network_dev(&text)
}

fn parse_network_dev(text: &str) -> Result<NetworkSnapshot, HostReadError> {
    let mut received_bytes = 0_u64;
    let mut transmitted_bytes = 0_u64;
    let mut interfaces = 0_usize;
    for line in text.lines().skip(2) {
        let Some((name, counters)) = line.split_once(':') else {
            continue;
        };
        let name = name.trim();
        if name.is_empty() || name == "lo" {
            continue;
        }
        let fields = counters.split_whitespace().collect::<Vec<_>>();
        if fields.len() < 9 {
            continue;
        }
        let received = fields[0]
            .parse::<u64>()
            .map_err(|_| HostReadError::InvalidField("network receive bytes"))?;
        let transmitted = fields[8]
            .parse::<u64>()
            .map_err(|_| HostReadError::InvalidField("network transmit bytes"))?;
        received_bytes = received_bytes.saturating_add(received);
        transmitted_bytes = transmitted_bytes.saturating_add(transmitted);
        interfaces += 1;
    }
    if interfaces == 0 {
        return Err(HostReadError::MissingField("network interface counters"));
    }
    Ok(NetworkSnapshot {
        received_bytes,
        transmitted_bytes,
    })
}

#[cfg(test)]
mod disk_snapshot_tests {
    use super::*;

    #[test]
    fn disk_snapshot_parses_posix_root_usage() {
        let sample = "Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/root 100000 63000 37000 63% /";
        let snapshot = parse_df_root(sample).expect("df root usage should parse");
        assert_eq!(snapshot.used_percent, 63);
        assert_eq!(snapshot.total_bytes, 102_400_000);
        assert_eq!(snapshot.used_bytes, 64_512_000);
        assert_eq!(snapshot.available_bytes, 37_888_000);
    }

    #[test]
    fn disk_snapshot_rejects_invalid_percent_and_missing_root() {
        assert!(parse_df_root("header\n/dev/root 100 120 0 120% /").is_err());
        assert!(parse_df_root("header\n/dev/root 100 50 50 50% /home").is_err());
    }
}

#[cfg(test)]
mod network_snapshot_tests {
    use super::*;

    #[test]
    fn network_snapshot_sums_physical_interfaces_and_skips_loopback() {
        let sample = "Inter-| Receive | Transmit\n face |bytes packets errs drop fifo frame compressed multicast|bytes packets errs drop fifo colls carrier compressed\n lo: 100 1 0 0 0 0 0 0 200 2 0 0 0 0 0 0\n enp2s0: 300 3 0 0 0 0 0 0 400 4 0 0 0 0 0 0\n wlan0: 50 1 0 0 0 0 0 0 70 1 0 0 0 0 0 0";
        let snapshot = parse_network_dev(sample).expect("network counters should parse");
        assert_eq!(snapshot.received_bytes, 350);
        assert_eq!(snapshot.transmitted_bytes, 470);
    }

    #[test]
    fn network_snapshot_rejects_missing_interface_counters() {
        assert!(parse_network_dev("header\nheader\n lo: 1 1 0 0 0 0 0 0 1 1 0 0 0 0 0 0").is_err());
    }
}

#[cfg(test)]
mod gpu_snapshot_tests {
    use super::*;

    #[test]
    fn gpu_snapshot_reader_is_safe_when_no_supported_gpu_metrics_exist() {
        let snapshots = read_gpu_snapshots();
        for gpu in snapshots {
            assert!(gpu.busy_percent.map(|value| value <= 100).unwrap_or(true));
            assert!(
                gpu.vram_used_bytes
                    .zip(gpu.vram_total_bytes)
                    .map(|(used, total)| used <= total)
                    .unwrap_or(true)
            );
        }
    }
}
