//! Optional Noctalia Shell theme IPC integration.
//! Reads the shell's resolved mode/palette and changes it only on explicit UI
//! action. It never edits Noctalia settings files directly.

use std::{env, time::Duration};

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct NoctaliaThemeSnapshot {
    pub mode: String,
    pub palette: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum NoctaliaProviderError {
    ProviderMissing,
    CommandFailed(String),
    InvalidOutput(String),
}

impl std::fmt::Display for NoctaliaProviderError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::ProviderMissing => write!(f, "Noctalia CLI is unavailable"),
            Self::CommandFailed(message) => write!(f, "Noctalia theme IPC failed: {message}"),
            Self::InvalidOutput(message) => {
                write!(f, "Noctalia returned unexpected theme data: {message}")
            }
        }
    }
}

impl std::error::Error for NoctaliaProviderError {}

fn noctalia(args: &[&str]) -> Result<String, NoctaliaProviderError> {
    let path = env::var_os("PATH").ok_or(NoctaliaProviderError::ProviderMissing)?;
    if !env::split_paths(&path).any(|directory| directory.join("noctalia").is_file()) {
        return Err(NoctaliaProviderError::ProviderMissing);
    }
    let output = super::providers::command_output_timeout("noctalia", args, Duration::from_secs(4))
        .map_err(|error| NoctaliaProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(NoctaliaProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    Ok(String::from_utf8_lossy(&output.stdout).trim().to_owned())
}

/// Read Noctalia's currently resolved mode and active palette through official IPC.
fn parse_noctalia_theme(
    mode: &str,
    palette: &str,
) -> Result<NoctaliaThemeSnapshot, NoctaliaProviderError> {
    let mode = mode.trim();
    let palette = palette.trim();
    if !matches!(mode, "dark" | "light") {
        return Err(NoctaliaProviderError::InvalidOutput(mode.to_owned()));
    }
    if palette.is_empty() {
        return Err(NoctaliaProviderError::InvalidOutput(
            "Noctalia color scheme is empty".to_owned(),
        ));
    }
    Ok(NoctaliaThemeSnapshot {
        mode: mode.to_owned(),
        palette: palette.to_owned(),
    })
}

pub fn read_noctalia_theme() -> Result<NoctaliaThemeSnapshot, NoctaliaProviderError> {
    let mode = noctalia(&["msg", "theme-mode-get"])?;
    let palette = noctalia(&["msg", "color-scheme-get"])?;
    parse_noctalia_theme(&mode, &palette)
}

/// Set Noctalia's global mode by explicit user request, then verify read-back.
pub fn set_noctalia_theme_mode(mode: &str) -> Result<NoctaliaThemeSnapshot, NoctaliaProviderError> {
    if !matches!(mode, "dark" | "light" | "auto") {
        return Err(NoctaliaProviderError::InvalidOutput(
            "mode must be dark, light or auto".to_owned(),
        ));
    }
    let _ = noctalia(&["msg", "theme-mode-set", mode])?;
    let snapshot = read_noctalia_theme()?;
    if mode != "auto" && snapshot.mode != mode {
        return Err(NoctaliaProviderError::CommandFailed(format!(
            "theme mode read-back is {}, expected {mode}",
            snapshot.mode
        )));
    }
    Ok(snapshot)
}

/// Read Noctalia's notification Do Not Disturb state.
fn parse_noctalia_dnd(output: &str) -> Result<bool, NoctaliaProviderError> {
    match output.trim().to_ascii_lowercase().as_str() {
        "on" | "enabled" | "true" => Ok(true),
        "off" | "disabled" | "false" => Ok(false),
        other => Err(NoctaliaProviderError::InvalidOutput(other.to_owned())),
    }
}

pub fn read_noctalia_dnd() -> Result<bool, NoctaliaProviderError> {
    let output = noctalia(&["msg", "notification-dnd-status"])?;
    parse_noctalia_dnd(&output)
}

/// Set Noctalia toast suppression and verify the actual DND state.
pub fn set_noctalia_dnd(enabled: bool) -> Result<bool, NoctaliaProviderError> {
    let value = if enabled { "on" } else { "off" };
    let _ = noctalia(&["msg", "notification-dnd-set", value])?;
    let actual = read_noctalia_dnd()?;
    if actual != enabled {
        return Err(NoctaliaProviderError::CommandFailed(format!(
            "DND read-back is {actual}, expected {enabled}"
        )));
    }
    Ok(actual)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn theme_parser_accepts_valid_mode_and_nonempty_palette() {
        assert_eq!(
            parse_noctalia_theme(" dark ", "  Catppuccin  ").unwrap(),
            NoctaliaThemeSnapshot {
                mode: "dark".to_owned(),
                palette: "Catppuccin".to_owned()
            }
        );
    }

    #[test]
    fn theme_parser_rejects_unknown_mode_and_empty_palette() {
        assert!(matches!(
            parse_noctalia_theme("auto", "Default"),
            Err(NoctaliaProviderError::InvalidOutput(_))
        ));
        assert!(matches!(
            parse_noctalia_theme("light", " "),
            Err(NoctaliaProviderError::InvalidOutput(_))
        ));
    }

    #[test]
    fn dnd_parser_accepts_boolean_words_and_trims_whitespace() {
        for value in ["on", "enabled", "true", " ON\n"] {
            assert_eq!(parse_noctalia_dnd(value), Ok(true));
        }
        for value in ["off", "disabled", "false", " OFF\n"] {
            assert_eq!(parse_noctalia_dnd(value), Ok(false));
        }
    }

    #[test]
    fn dnd_parser_rejects_unknown_or_empty_provider_output() {
        assert!(matches!(
            parse_noctalia_dnd("toggle"),
            Err(NoctaliaProviderError::InvalidOutput(_))
        ));
        assert!(matches!(
            parse_noctalia_dnd(""),
            Err(NoctaliaProviderError::InvalidOutput(_))
        ));
    }
}
