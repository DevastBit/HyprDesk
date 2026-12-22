//! NetworkManager CLI read-only provider. Mutating connection operations are
//! intentionally not exposed here until secret handling and authorization are
//! implemented through a dedicated safe backend.

use std::time::Duration;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct WifiNetwork {
    pub in_use: bool,
    pub ssid: String,
    pub signal_percent: Option<u8>,
    pub security: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct WifiSnapshot {
    pub radio_enabled: bool,
    pub networks: Vec<WifiNetwork>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum NetworkProviderError {
    ProviderMissing,
    CommandFailed(String),
    InvalidOutput(String),
}

impl std::fmt::Display for NetworkProviderError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::ProviderMissing => write!(f, "NetworkManager CLI (nmcli) is unavailable"),
            Self::CommandFailed(message) => write!(f, "NetworkManager query failed: {message}"),
            Self::InvalidOutput(message) => {
                write!(f, "NetworkManager returned unexpected data: {message}")
            }
        }
    }
}

impl std::error::Error for NetworkProviderError {}

fn nmcli(args: &[&str]) -> Result<String, NetworkProviderError> {
    if !super::providers::discover_provider_capabilities().network_manager_cli {
        return Err(NetworkProviderError::ProviderMissing);
    }
    let output = super::providers::command_output_timeout("nmcli", args, Duration::from_secs(6))
        .map_err(|error| NetworkProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(NetworkProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    String::from_utf8(output.stdout)
        .map_err(|error| NetworkProviderError::InvalidOutput(error.to_string()))
}

fn split_nmcli_fields(line: &str, expected: usize) -> Vec<String> {
    let mut fields = Vec::with_capacity(expected);
    let mut current = String::new();
    let mut escaped = false;
    for character in line.chars() {
        if escaped {
            current.push(character);
            escaped = false;
            continue;
        }
        if character == '\\' {
            escaped = true;
            continue;
        }
        if character == ':' && fields.len() + 1 < expected {
            fields.push(std::mem::take(&mut current));
        } else {
            current.push(character);
        }
    }
    if escaped {
        current.push('\\');
    }
    fields.push(current);
    fields
}

/// Query current Wi-Fi radio state and visible network scan results from the
/// actual NetworkManager daemon. Empty SSIDs and malformed rows are skipped.
pub fn read_wifi_snapshot() -> Result<WifiSnapshot, NetworkProviderError> {
    let radio = nmcli(&["-t", "-f", "WIFI", "general"])?;
    let radio_enabled = match radio.trim() {
        "enabled" => true,
        "disabled" => false,
        other => return Err(NetworkProviderError::InvalidOutput(other.to_owned())),
    };
    if !radio_enabled {
        return Ok(WifiSnapshot {
            radio_enabled,
            networks: Vec::new(),
        });
    }

    let rows = nmcli(&[
        "-t",
        "-f",
        "IN-USE,SSID,SIGNAL,SECURITY",
        "device",
        "wifi",
        "list",
    ])?;
    let networks = rows
        .lines()
        .filter_map(|line| {
            let fields = split_nmcli_fields(line, 4);
            let in_use = fields.first()?.as_str() == "*";
            let ssid = fields.get(1)?.trim().to_owned();
            let signal = fields
                .get(2)?
                .parse::<u8>()
                .ok()
                .filter(|value| *value <= 100);
            let security = fields.get(3)?.trim().to_owned();
            if ssid.is_empty() {
                return None;
            }
            Some(WifiNetwork {
                in_use,
                ssid,
                signal_percent: signal,
                security,
            })
        })
        .collect();
    Ok(WifiSnapshot {
        radio_enabled,
        networks,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn nmcli_parser_keeps_escaped_colons_inside_ssid() {
        assert_eq!(
            split_nmcli_fields("*:Office\\:Guest:82:WPA2", 4),
            vec!["*", "Office:Guest", "82", "WPA2"]
        );
    }
    #[test]
    fn nmcli_parser_preserves_empty_fields_and_colons_in_final_field() {
        assert_eq!(
            split_nmcli_fields("Cafe\\:East:73:WPA2:Enterprise", 3),
            vec!["Cafe:East", "73", "WPA2:Enterprise"]
        );
        assert_eq!(split_nmcli_fields("::0:", 4), vec!["", "", "0", ""]);
    }

    #[test]
    fn nmcli_parser_keeps_trailing_backslash_literal() {
        assert_eq!(
            split_nmcli_fields("Office\\\\:61:WPA2", 3),
            vec!["Office\\", "61", "WPA2"]
        );
    }

    #[test]
    fn nmcli_parser_does_not_split_after_expected_field_count() {
        assert_eq!(
            split_nmcli_fields("eth0:ethernet:connected:Work:Profile", 4),
            vec!["eth0", "ethernet", "connected", "Work:Profile"]
        );
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct NetworkDevice {
    pub interface: String,
    pub kind: String,
    pub state: String,
    pub connection: Option<String>,
}

/// Read actual NetworkManager device/link state (Ethernet, Wi-Fi, etc.).
pub fn read_network_devices() -> Result<Vec<NetworkDevice>, NetworkProviderError> {
    let output = nmcli(&[
        "-t",
        "-f",
        "DEVICE,TYPE,STATE,CONNECTION",
        "device",
        "status",
    ])?;
    Ok(output
        .lines()
        .filter_map(|line| {
            let fields = split_nmcli_fields(line, 4);
            let interface = fields.first()?.trim().to_owned();
            let kind = fields.get(1)?.trim().to_owned();
            let state = fields.get(2)?.trim().to_owned();
            let connection = fields
                .get(3)
                .map(|value| value.trim().to_owned())
                .filter(|value| !value.is_empty() && *value != "--");
            if interface.is_empty() {
                return None;
            }
            Some(NetworkDevice {
                interface,
                kind,
                state,
                connection,
            })
        })
        .collect())
}

/// Change the NetworkManager Wi-Fi radio state using a fixed, non-secret
/// command and verify the result by reading authoritative state back.
pub fn set_wifi_radio(enabled: bool) -> Result<WifiSnapshot, NetworkProviderError> {
    let state = if enabled { "on" } else { "off" };
    let _ = nmcli(&["radio", "wifi", state])?;
    let snapshot = read_wifi_snapshot()?;
    if snapshot.radio_enabled != enabled {
        return Err(NetworkProviderError::CommandFailed(format!(
            "Wi-Fi radio read-back is {}, expected {enabled}",
            snapshot.radio_enabled
        )));
    }
    Ok(snapshot)
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SavedConnection {
    pub name: String,
    pub kind: String,
}

/// List saved NetworkManager profiles. Profile names are returned as data and
/// must be passed as a single argv value, never interpolated into a shell.
pub fn read_saved_connections() -> Result<Vec<SavedConnection>, NetworkProviderError> {
    let output = nmcli(&["-t", "-f", "NAME,TYPE", "connection", "show"])?;
    Ok(output
        .lines()
        .filter_map(|line| {
            let fields = split_nmcli_fields(line, 2);
            let name = fields.first()?.trim().to_owned();
            let kind = fields.get(1)?.trim().to_owned();
            if name.is_empty() {
                return None;
            }
            Some(SavedConnection { name, kind })
        })
        .collect())
}

/// Activate an existing saved profile without accepting or logging secrets.
/// NetworkManager's configured secret agent handles authentication; missing
/// credentials return an explicit backend error instead of an interactive UI hang.
pub fn activate_saved_connection(name: &str) -> Result<Vec<NetworkDevice>, NetworkProviderError> {
    if name.trim().is_empty() || name.chars().any(char::is_control) {
        return Err(NetworkProviderError::InvalidOutput(
            "invalid saved profile name".to_owned(),
        ));
    }
    let output = super::providers::command_output_timeout(
        "nmcli",
        &["--wait", "15", "connection", "up", "id", name],
        Duration::from_secs(20),
    )
    .map_err(|error| NetworkProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(NetworkProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    read_network_devices()
}

#[cfg(test)]
mod profile_validation_tests {
    use super::*;

    #[test]
    fn profile_names_reject_control_characters_before_command() {
        assert!(activate_saved_connection("office\nwifi").is_err());
        assert!(activate_saved_connection("  ").is_err());
    }
}

/// Deactivate an existing NetworkManager profile without shell interpolation.
pub fn deactivate_saved_connection(name: &str) -> Result<Vec<NetworkDevice>, NetworkProviderError> {
    if name.trim().is_empty() || name.chars().any(char::is_control) {
        return Err(NetworkProviderError::InvalidOutput(
            "invalid saved profile name".to_owned(),
        ));
    }
    let output = super::providers::command_output_timeout(
        "nmcli",
        &["--wait", "15", "connection", "down", "id", name],
        Duration::from_secs(20),
    )
    .map_err(|error| NetworkProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(NetworkProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    read_network_devices()
}
