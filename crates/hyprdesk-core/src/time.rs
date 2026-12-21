//! System clock/time-zone status and NTP policy through optional timedatectl.

use std::time::Duration;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TimeSnapshot {
    pub timezone: String,
    pub ntp_enabled: Option<bool>,
    pub synchronized: Option<bool>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum TimeProviderError {
    ProviderMissing,
    CommandFailed(String),
    InvalidOutput(String),
}

impl std::fmt::Display for TimeProviderError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::ProviderMissing => write!(f, "timedatectl is unavailable"),
            Self::CommandFailed(message) => write!(f, "Time service action failed: {message}"),
            Self::InvalidOutput(message) => {
                write!(f, "timedatectl returned unexpected data: {message}")
            }
        }
    }
}

impl std::error::Error for TimeProviderError {}

fn timedatectl(args: &[&str]) -> Result<String, TimeProviderError> {
    if !super::providers::discover_provider_capabilities().systemd_cli {
        return Err(TimeProviderError::ProviderMissing);
    }
    let output =
        super::providers::command_output_timeout("timedatectl", args, Duration::from_secs(5))
            .map_err(|error| TimeProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(TimeProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    Ok(String::from_utf8_lossy(&output.stdout).trim().to_owned())
}

pub fn read_time_snapshot() -> Result<TimeSnapshot, TimeProviderError> {
    let output = timedatectl(&[
        "show",
        "--property=Timezone",
        "--property=NTP",
        "--property=NTPSynchronized",
    ])?;
    let field = |key: &str| {
        output
            .lines()
            .find_map(|line| line.strip_prefix(&format!("{key}=")).map(str::to_owned))
    };
    let timezone =
        field("Timezone").ok_or_else(|| TimeProviderError::InvalidOutput(output.clone()))?;
    let parse_bool = |value: Option<String>| {
        value.and_then(|value| match value.as_str() {
            "yes" | "true" => Some(true),
            "no" | "false" => Some(false),
            _ => None,
        })
    };
    Ok(TimeSnapshot {
        timezone,
        ntp_enabled: parse_bool(field("NTP")),
        synchronized: parse_bool(field("NTPSynchronized")),
    })
}

/// Enable/disable NTP through systemd's existing authorization policy, then verify.
pub fn set_ntp_enabled(enabled: bool) -> Result<TimeSnapshot, TimeProviderError> {
    let value = if enabled { "true" } else { "false" };
    let _ = timedatectl(&["set-ntp", value])?;
    read_time_snapshot()
}
