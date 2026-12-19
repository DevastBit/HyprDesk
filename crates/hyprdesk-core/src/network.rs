//! NetworkManager CLI read-only provider. Mutating connection operations are
//! intentionally not exposed here until secret handling and authorization are
//! implemented through a dedicated safe backend.

use std::process::Command;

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
            Self::InvalidOutput(message) => write!(f, "NetworkManager returned unexpected data: {message}"),
        }
    }
}

impl std::error::Error for NetworkProviderError {}

fn nmcli(args: &[&str]) -> Result<String, NetworkProviderError> {
    if !super::providers::discover_provider_capabilities().network_manager_cli {
        return Err(NetworkProviderError::ProviderMissing);
    }
    let output = Command::new("nmcli")
        .args(args)
        .output()
        .map_err(|error| NetworkProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(NetworkProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    String::from_utf8(output.stdout)
        .map_err(|error| NetworkProviderError::InvalidOutput(error.to_string()))
}

fn split_nmcli_fields(line: &str, expected: usize) -> Vec<String> {\n    let mut fields = Vec::with_capacity(expected);\n    let mut current = String::new();\n    let mut escaped = false;\n    for character in line.chars() {\n        if escaped { current.push(character); escaped = false; continue; }\n        if character == \\\\ { escaped = true; continue; }\n        if character == ':' && fields.len() + 1 < expected { fields.push(std::mem::take(&mut current)); }\n        else { current.push(character); }\n    }\n    if escaped { current.push(\\\\); }\n    fields.push(current);\n    fields\n}\n\n/// Query current Wi-Fi radio state and visible network scan results from the
/// actual NetworkManager daemon. Empty SSIDs and malformed rows are skipped.
pub fn read_wifi_snapshot() -> Result<WifiSnapshot, NetworkProviderError> {
    let radio = nmcli(&["-t", "-f", "WIFI", "general"])?;
    let radio_enabled = match radio.trim() {
        "enabled" => true,
        "disabled" => false,
        other => return Err(NetworkProviderError::InvalidOutput(other.to_owned())),
    };
    if !radio_enabled {
        return Ok(WifiSnapshot { radio_enabled, networks: Vec::new() });
    }

    let rows = nmcli(&["-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list"])?;
    let networks = rows.lines().filter_map(|line| {
        let mut fields = line.splitn(4, ':');
        let in_use = fields.next()? == "*";
        let ssid = fields.next()?.trim().to_owned();
        let signal = fields.next()?.parse::<u8>().ok().filter(|value| *value <= 100);
        let security = fields.next()?.trim().to_owned();
        if ssid.is_empty() { return None; }
        Some(WifiNetwork { in_use, ssid, signal_percent: signal, security })
    }).collect();
    Ok(WifiSnapshot { radio_enabled, networks })
}
\n#[cfg(test)]\nmod tests {\n    use super::*;\n\n    #[test]\n    fn nmcli_parser_keeps_escaped_colons_inside_ssid() {\n        assert_eq!(split_nmcli_fields(\"*:Office\\\\:Guest:82:WPA2\", 4), vec![\"*\", \"Office:Guest\", \"82\", \"WPA2\"]);\n    }\n}\n