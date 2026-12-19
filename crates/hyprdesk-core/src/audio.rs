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
    let volume = output.split_whitespace().find_map(|field| field.parse::<f32>().ok())
        .filter(|value| value.is_finite() && (0.0..=10.0).contains(value))
        .ok_or_else(|| AudioProviderError::InvalidOutput(output.trim().to_owned()))?;
    Ok(AudioSnapshot { volume, muted: output.contains("MUTED") })
}

/// Set default sink volume in PipeWire's 0.0–1.5 range and read back.
pub fn set_default_audio_volume(volume: f32) -> Result<AudioSnapshot, AudioProviderError> {
    if !volume.is_finite() || !(0.0..=1.5).contains(&volume) {
        return Err(AudioProviderError::InvalidOutput("volume must be between 0.0 and 1.5".to_owned()));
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
        assert!(matches!(set_default_audio_volume(1.6), Err(AudioProviderError::InvalidOutput(_))));
        assert!(matches!(set_default_audio_volume(f32::NAN), Err(AudioProviderError::InvalidOutput(_))));
    }
}
