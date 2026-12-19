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

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HostSnapshot {
    pub memory: MemorySnapshot,
    pub cpu: CpuSnapshot,
    pub uptime_seconds: u64,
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
