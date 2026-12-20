//! PipeWire/WirePlumber default sink volume and mute controls via wpctl.

use std::process::Command;

#[derive(Debug, Clone, PartialEq)]
pub struct AudioSnapshot {
    pub volume: f32,
    pub muted: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum AudioProviderError {
    ProviderMissing,
    CommandFailed(String),
    InvalidOutput(String),
}

impl std::fmt::Display for AudioProviderError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::ProviderMissing => write!(f, "wpctl (PipeWire/WirePlumber) is unavailable"),
            Self::CommandFailed(message) => write!(f, "Audio control failed: {message}"),
            Self::InvalidOutput(message) => write!(f, "wpctl returned unexpected data: {message}"),
        }
    }
}

impl std::error::Error for AudioProviderError {}

fn wpctl(args: &[&str]) -> Result<String, AudioProviderError> {
    if !super::providers::discover_provider_capabilities().pipewire_cli {
        return Err(AudioProviderError::ProviderMissing);
    }
    let output = Command::new("wpctl")
        .args(args)
        .output()
        .map_err(|error| AudioProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(AudioProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    String::from_utf8(output.stdout)
        .map_err(|error| AudioProviderError::InvalidOutput(error.to_string()))
}

/// Read the real default PipeWire sink volume and mute state.
pub fn read_default_audio() -> Result<AudioSnapshot, AudioProviderError> {
    let output = wpctl(&["get-volume", "@DEFAULT_AUDIO_SINK@"])?;
    let volume = output
        .split_whitespace()
        .find_map(|field| field.parse::<f32>().ok())
        .filter(|value| value.is_finite() && (0.0..=10.0).contains(value))
        .ok_or_else(|| AudioProviderError::InvalidOutput(output.trim().to_owned()))?;
    Ok(AudioSnapshot {
        volume,
        muted: output.contains("MUTED"),
    })
}

/// Set default sink volume in PipeWire's 0.0–1.5 range and read back.
pub fn set_default_audio_volume(volume: f32) -> Result<AudioSnapshot, AudioProviderError> {
    if !volume.is_finite() || !(0.0..=1.5).contains(&volume) {
        return Err(AudioProviderError::InvalidOutput(
            "volume must be between 0.0 and 1.5".to_owned(),
        ));
    }
    let value = format!("{volume:.2}");
    let _ = wpctl(&["set-volume", "@DEFAULT_AUDIO_SINK@", &value])?;
    read_default_audio()
}

/// Set default sink mute state and read back from PipeWire.
pub fn set_default_audio_mute(muted: bool) -> Result<AudioSnapshot, AudioProviderError> {
    let value = if muted { "1" } else { "0" };
    let _ = wpctl(&["set-mute", "@DEFAULT_AUDIO_SINK@", value])?;
    read_default_audio()
}

#[cfg(test)]
mod validation_tests {
    use super::*;

    #[test]
    fn volume_rejects_out_of_range_before_provider_call() {
        assert!(matches!(
            set_default_audio_volume(1.6),
            Err(AudioProviderError::InvalidOutput(_))
        ));
        assert!(matches!(
            set_default_audio_volume(f32::NAN),
            Err(AudioProviderError::InvalidOutput(_))
        ));
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct AudioDevice {
    pub id: u32,
    pub name: String,
    pub is_default: bool,
    pub is_input: bool,
}

/// Parse wpctl status output for listed sink/source devices. Only numeric IDs
/// from the provider's own output are retained; unrelated nodes are ignored.
pub fn parse_audio_devices(output: &str) -> Vec<AudioDevice> {
    let mut section_input = false;
    let mut in_devices = false;
    let mut devices = Vec::new();
    for line in output.lines() {
        let trimmed = line.trim();
        // wpctl prefixes section headings with tree glyphs like "├─ Sinks:".
        let heading = trimmed.trim_start_matches(['│', '├', '└', '─', ' ']).trim();
        if heading == "Sinks:" {
            section_input = false;
            in_devices = true;
            continue;
        }
        if heading == "Sources:" {
            section_input = true;
            in_devices = true;
            continue;
        }
        if heading.ends_with(':') {
            in_devices = false;
        }
        if !in_devices {
            continue;
        }
        let line = trimmed
            .trim_start_matches('│')
            .trim_start_matches('├')
            .trim_start_matches('└')
            .trim();
        let is_default = line.starts_with('*');
        let line = line.trim_start_matches('*').trim();
        let Some((id, name)) = line.split_once('.') else {
            continue;
        };
        let Ok(id) = id.trim().parse::<u32>() else {
            continue;
        };
        let name = name.trim();
        if name.is_empty() {
            continue;
        }
        devices.push(AudioDevice {
            id,
            name: name.to_owned(),
            is_default,
            is_input: section_input,
        });
    }
    devices
}

/// Return actual PipeWire output and input device inventory from wpctl.
pub fn read_audio_devices() -> Result<Vec<AudioDevice>, AudioProviderError> {
    let output = wpctl(&["status"])?;
    Ok(parse_audio_devices(&output))
}

/// Select a listed output sink by numeric wpctl object ID and read back the inventory.
pub fn set_default_audio_device(id: u32) -> Result<Vec<AudioDevice>, AudioProviderError> {
    if id == 0 || id > 1_000_000 {
        return Err(AudioProviderError::InvalidOutput(
            "audio device ID is outside the allowed range".to_owned(),
        ));
    }
    let value = id.to_string();
    let _ = wpctl(&["set-default", value.as_str()])?;
    read_audio_devices()
}

#[cfg(test)]
mod device_parser_tests {
    use super::*;

    #[test]
    fn parses_default_sink_and_source_numeric_ids() {
        let output = "Audio\n ├─ Sinks:\n │  * 42. Built-in Audio Analog Stereo [vol: 0.70]\n │    53. USB Headset [vol: 0.50]\n ├─ Sources:\n │  * 61. Built-in Mic [vol: 0.80]\n";
        let devices = parse_audio_devices(output);
        assert_eq!(devices.len(), 3);
        assert_eq!(devices[0].id, 42);
        assert!(devices[0].is_default);
        assert!(!devices[0].is_input);
        assert!(devices[2].is_input);
    }
}
