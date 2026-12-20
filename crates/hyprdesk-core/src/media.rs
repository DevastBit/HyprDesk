//! MPRIS media-player metadata and transport controls via playerctl.

use std::process::Command;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MediaSnapshot {
    pub player: Option<String>,
    pub status: Option<String>,
    pub metadata: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MediaProviderError {
    ProviderMissing,
    CommandFailed(String),
}

impl std::fmt::Display for MediaProviderError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::ProviderMissing => write!(f, "playerctl (MPRIS) is unavailable"),
            Self::CommandFailed(message) => write!(f, "MPRIS query/action failed: {message}"),
        }
    }
}

impl std::error::Error for MediaProviderError {}

fn playerctl(args: &[&str]) -> Result<String, MediaProviderError> {
    if !super::providers::discover_provider_capabilities().mpris_player_cli {
        return Err(MediaProviderError::ProviderMissing);
    }
    let output = Command::new("playerctl")
        .args(args)
        .output()
        .map_err(|error| MediaProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(MediaProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    Ok(String::from_utf8_lossy(&output.stdout).trim().to_owned())
}

/// Read the active MPRIS player status and metadata; no player is an explicit error.
pub fn read_media_snapshot() -> Result<MediaSnapshot, MediaProviderError> {
    let player = playerctl(&["-l"])?;
    let player_name = player.lines().next().map(str::to_owned);
    let status = playerctl(&["status"]).ok();
    let metadata = playerctl(&["metadata", "--format", "{{artist}} — {{title}} · {{album}}"]).ok();
    Ok(MediaSnapshot {
        player: player_name,
        status,
        metadata,
    })
}

/// Send MPRIS transport actions and report player/backend failures.
pub fn media_transport(action: &str) -> Result<(), MediaProviderError> {
    let command = match action {
        "play-pause" => "play-pause",
        "next" => "next",
        "previous" => "previous",
        _ => {
            return Err(MediaProviderError::CommandFailed(
                "unsupported transport action".to_owned(),
            ));
        }
    };
    let _ = playerctl(&[command])?;
    Ok(())
}
