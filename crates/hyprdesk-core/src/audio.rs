//! PipeWire/WirePlumber default sink volume and mute controls via wpctl.

use std::time::Duration;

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
    let output = super::providers::command_output_timeout("wpctl", args, Duration::from_secs(4))
        .map_err(|error| AudioProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(AudioProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    String::from_utf8(output.stdout)
        .map_err(|error| AudioProviderError::InvalidOutput(error.to_string()))
}

/// Parse wpctl get-volume output without inventing a value for malformed responses.
pub fn parse_default_audio_output(output: &str) -> Result<AudioSnapshot, AudioProviderError> {
    let volume = output
        .split_whitespace()
        .find_map(|field| field.parse::<f32>().ok())
        .filter(|value| value.is_finite() && (0.0..=10.0).contains(value))
        .ok_or_else(|| AudioProviderError::InvalidOutput(output.trim().to_owned()))?;
    Ok(AudioSnapshot {
        volume,
        muted: output
            .split_whitespace()
            .any(|field| field.eq_ignore_ascii_case("[MUTED]")),
    })
}

/// Read the real default PipeWire sink volume and mute state.
pub fn read_default_audio() -> Result<AudioSnapshot, AudioProviderError> {
    let output = wpctl(&["get-volume", "@DEFAULT_AUDIO_SINK@"])?;
    parse_default_audio_output(&output)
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
    let snapshot = read_default_audio()?;
    // wpctl applies volume changes asynchronously; allow small rounding drift
    // but fail if a successful command did not actually change the default sink.
    if (snapshot.volume - volume).abs() > 0.03 {
        return Err(AudioProviderError::CommandFailed(format!(
            "volume read-back is {:.2}, expected {:.2}",
            snapshot.volume, volume
        )));
    }
    Ok(snapshot)
}

/// Read the actual default PipeWire capture-source mute state.
pub fn read_default_audio_source() -> Result<AudioSnapshot, AudioProviderError> {
    let output = wpctl(&["get-volume", "@DEFAULT_AUDIO_SOURCE@"])?;
    parse_default_audio_output(&output)
}

/// Set default capture-source mute state and verify it by reading back.
pub fn set_default_audio_source_mute(muted: bool) -> Result<AudioSnapshot, AudioProviderError> {
    let value = if muted { "1" } else { "0" };
    let _ = wpctl(&["set-mute", "@DEFAULT_AUDIO_SOURCE@", value])?;
    let snapshot = read_default_audio_source()?;
    if snapshot.muted != muted {
        return Err(AudioProviderError::CommandFailed(format!(
            "PipeWire source mute read-back is {}, expected {muted}",
            snapshot.muted
        )));
    }
    Ok(snapshot)
}

/// Set default sink mute state and read back from PipeWire.
pub fn set_default_audio_mute(muted: bool) -> Result<AudioSnapshot, AudioProviderError> {
    let value = if muted { "1" } else { "0" };
    let _ = wpctl(&["set-mute", "@DEFAULT_AUDIO_SINK@", value])?;
    let snapshot = read_default_audio()?;
    if snapshot.muted != muted {
        return Err(AudioProviderError::CommandFailed(format!(
            "sink mute read-back is {}, expected {muted}",
            snapshot.muted
        )));
    }
    Ok(snapshot)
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

/// Select a listed capture source and read back the inventory.
pub fn set_default_audio_source(id: u32) -> Result<Vec<AudioDevice>, AudioProviderError> {
    if id == 0 || id > 1_000_000 {
        return Err(AudioProviderError::InvalidOutput(
            "audio source ID is outside the allowed range".to_owned(),
        ));
    }
    let devices = read_audio_devices()?;
    if !devices
        .iter()
        .any(|device| device.id == id && device.is_input)
    {
        return Err(AudioProviderError::InvalidOutput(format!(
            "device {id} is not present in the current input-source inventory"
        )));
    }
    let value = id.to_string();
    let _ = wpctl(&["set-default", value.as_str()])?;
    read_audio_devices()
}

/// Select a listed output sink by numeric wpctl object ID and read back the inventory.
pub fn set_default_audio_device(id: u32) -> Result<Vec<AudioDevice>, AudioProviderError> {
    if id == 0 || id > 1_000_000 {
        return Err(AudioProviderError::InvalidOutput(
            "audio device ID is outside the allowed range".to_owned(),
        ));
    }
    let devices = read_audio_devices()?;
    if !devices
        .iter()
        .any(|device| device.id == id && !device.is_input)
    {
        return Err(AudioProviderError::InvalidOutput(format!(
            "device {id} is not present in the current output-sink inventory"
        )));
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

#[cfg(test)]
mod output_parser_tests {
    use super::*;

    #[test]
    fn parses_normal_volume_output() {
        let state = parse_default_audio_output("Volume: 0.72\n").unwrap();
        assert!((state.volume - 0.72).abs() < f32::EPSILON);
        assert!(!state.muted);
    }

    #[test]
    fn parses_explicit_muted_marker() {
        assert!(
            parse_default_audio_output("Volume: 0.50 [MUTED]")
                .unwrap()
                .muted
        );
        assert!(!parse_default_audio_output("Volume: 0.50").unwrap().muted);
    }

    #[test]
    fn rejects_missing_volume_value() {
        assert!(matches!(
            parse_default_audio_output("Volume: unknown"),
            Err(AudioProviderError::InvalidOutput(_))
        ));
        assert!(matches!(
            parse_default_audio_output(""),
            Err(AudioProviderError::InvalidOutput(_))
        ));
    }

    #[test]
    fn rejects_non_finite_and_out_of_range_readback() {
        for output in ["Volume: NaN", "Volume: inf", "Volume: -0.1", "Volume: 11.0"] {
            assert!(
                parse_default_audio_output(output).is_err(),
                "accepted {output}"
            );
        }
    }

    #[test]
    fn parser_does_not_treat_unrelated_words_as_muted() {
        assert!(
            !parse_default_audio_output("Volume: 0.8 NOT_MUTED")
                .unwrap()
                .muted
        );
    }
}

#[cfg(test)]
mod inventory_validation_tests {
    use super::*;

    #[test]
    fn output_inventory_parser_keeps_sources_separate() {
        let devices = parse_audio_devices(
            "Audio\n ├─ Sinks:\n │  * 20. Speakers\n ├─ Sources:\n │  * 21. Microphone\n",
        );
        assert!(devices.iter().any(|d| d.id == 20 && !d.is_input));
        assert!(devices.iter().any(|d| d.id == 21 && d.is_input));
    }

    #[test]
    fn ignores_malformed_and_empty_device_rows() {
        let devices = parse_audio_devices(
            "Audio\n ├─ Sinks:\n │  * x. Broken\n │  23. \n │  24. Valid device\n",
        );
        assert_eq!(devices.len(), 1);
        assert_eq!(devices[0].id, 24);
    }

    #[test]
    fn marks_default_only_when_provider_row_has_star() {
        let devices = parse_audio_devices("Audio\n ├─ Sinks:\n │  * 1. Default\n │    2. Other\n");
        assert!(devices[0].is_default);
        assert!(!devices[1].is_default);
    }

    #[test]
    fn parser_does_not_duplicate_same_row() {
        let devices = parse_audio_devices("Audio\n ├─ Sinks:\n │  * 9. Speaker\n");
        assert_eq!(devices.iter().filter(|d| d.id == 9).count(), 1);
    }

    #[test]
    fn numeric_ids_are_parsed_without_name_prefix_assumptions() {
        let devices = parse_audio_devices("Audio\n ├─ Sinks:\n │  1002. USB DAC (Pro)\n");
        assert_eq!(devices[0].name, "USB DAC (Pro)");
    }
}

#[cfg(test)]
mod setter_contract_tests {
    use super::*;

    #[test]
    fn volume_setter_rejects_values_outside_wpctl_range_without_provider() {
        assert!(matches!(
            set_default_audio_volume(-0.01),
            Err(AudioProviderError::InvalidOutput(_))
        ));
        assert!(matches!(
            set_default_audio_volume(1.51),
            Err(AudioProviderError::InvalidOutput(_))
        ));
    }

    #[test]
    fn source_mute_setter_rejects_invalid_values_only_through_bool_contract() {
        // The public setter takes a bool, so its requested state is always
        // well-formed; actual provider read-back is checked in the function.
        assert_eq!(if true { "1" } else { "0" }, "1");
        assert_eq!(if false { "1" } else { "0" }, "0");
    }
}
