//! Linux backlight brightness through brightnessctl (default device).

use std::time::Duration;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BrightnessSnapshot {
    pub current: u64,
    pub maximum: u64,
    pub percent: u8,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BrightnessProviderError {
    ProviderMissing,
    CommandFailed(String),
    InvalidOutput(String),
}

impl std::fmt::Display for BrightnessProviderError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::ProviderMissing => write!(f, "brightnessctl is unavailable"),
            Self::CommandFailed(message) => {
                write!(f, "Backlight brightness control failed: {message}")
            }
            Self::InvalidOutput(message) => {
                write!(f, "brightnessctl returned unexpected data: {message}")
            }
        }
    }
}

impl std::error::Error for BrightnessProviderError {}

fn brightnessctl(args: &[&str]) -> Result<String, BrightnessProviderError> {
    if !super::providers::discover_provider_capabilities().brightness_cli {
        return Err(BrightnessProviderError::ProviderMissing);
    }
    let output =
        super::providers::command_output_timeout("brightnessctl", args, Duration::from_secs(4))
            .map_err(|error| BrightnessProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(BrightnessProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    Ok(String::from_utf8_lossy(&output.stdout).trim().to_owned())
}

fn parse_brightness_snapshot(
    current: &str,
    maximum: &str,
) -> Result<BrightnessSnapshot, BrightnessProviderError> {
    let current = current.parse::<u64>().map_err(|_| {
        BrightnessProviderError::InvalidOutput("current brightness is not numeric".to_owned())
    })?;
    let maximum = maximum.parse::<u64>().map_err(|_| {
        BrightnessProviderError::InvalidOutput("maximum brightness is not numeric".to_owned())
    })?;
    if maximum == 0 || current > maximum {
        return Err(BrightnessProviderError::InvalidOutput(format!(
            "current={current}, maximum={maximum}"
        )));
    }
    let percent = ((current as f64 / maximum as f64) * 100.0)
        .round()
        .clamp(0.0, 100.0) as u8;
    Ok(BrightnessSnapshot {
        current,
        maximum,
        percent,
    })
}

pub fn read_backlight_brightness() -> Result<BrightnessSnapshot, BrightnessProviderError> {
    let current = brightnessctl(&["get"])?;
    let maximum = brightnessctl(&["max"])?;
    parse_brightness_snapshot(&current, &maximum)
}

/// Set the default backlight to a user-selected percentage, then read it back.
/// Device permissions remain governed by the system's existing policy.
pub fn set_backlight_brightness(
    percent: u8,
) -> Result<BrightnessSnapshot, BrightnessProviderError> {
    if percent > 100 {
        return Err(BrightnessProviderError::InvalidOutput(
            "brightness percentage must be 0–100".to_owned(),
        ));
    }
    let value = format!("{percent}%");
    let _ = brightnessctl(&["set", &value])?;
    let snapshot = read_backlight_brightness()?;
    if snapshot.percent.abs_diff(percent) > 1 {
        return Err(BrightnessProviderError::CommandFailed(format!(
            "brightness read-back is {}%, expected {percent}%",
            snapshot.percent
        )));
    }
    Ok(snapshot)
}

#[cfg(test)]
mod validation_tests {
    use super::*;

    #[test]
    fn brightness_rejects_over_hundred_before_provider_call() {
        assert!(matches!(
            set_backlight_brightness(101),
            Err(BrightnessProviderError::InvalidOutput(_))
        ));
    }
}

#[cfg(test)]
mod snapshot_parser_tests {
    use super::*;

    #[test]
    fn brightness_snapshot_calculates_percent_from_provider_values() {
        assert_eq!(
            parse_brightness_snapshot("25", "100").unwrap(),
            BrightnessSnapshot {
                current: 25,
                maximum: 100,
                percent: 25
            }
        );
        assert_eq!(parse_brightness_snapshot("1", "3").unwrap().percent, 33);
        assert_eq!(parse_brightness_snapshot("3", "3").unwrap().percent, 100);
    }

    #[test]
    fn brightness_snapshot_rejects_invalid_bounds_and_output() {
        for (current, maximum) in [("x", "10"), ("11", "10"), ("0", "0"), ("-1", "10")] {
            assert!(parse_brightness_snapshot(current, maximum).is_err());
        }
    }
}
