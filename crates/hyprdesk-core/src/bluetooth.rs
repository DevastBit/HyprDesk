//! BlueZ bluetoothctl adapter status and power control.

use std::process::Command;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BluetoothSnapshot {
    pub adapter_name: Option<String>,
    pub address: Option<String>,
    pub powered: Option<bool>,
    pub discovering: Option<bool>,
    pub paired_devices: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BluetoothProviderError {
    ProviderMissing,
    CommandFailed(String),
    InvalidOutput(String),
}

impl std::fmt::Display for BluetoothProviderError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::ProviderMissing => write!(f, "BlueZ bluetoothctl is unavailable"),
            Self::CommandFailed(message) => write!(f, "BlueZ command failed: {message}"),
            Self::InvalidOutput(message) => write!(f, "BlueZ returned unexpected data: {message}"),
        }
    }
}

impl std::error::Error for BluetoothProviderError {}

fn bluetoothctl(args: &[&str]) -> Result<String, BluetoothProviderError> {
    if !super::providers::discover_provider_capabilities().bluez_cli {
        return Err(BluetoothProviderError::ProviderMissing);
    }
    let output = Command::new("bluetoothctl")
        .args(args)
        .output()
        .map_err(|error| BluetoothProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(BluetoothProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    String::from_utf8(output.stdout)
        .map_err(|error| BluetoothProviderError::InvalidOutput(error.to_string()))
}

/// Read BlueZ's actual default adapter and paired device list.
pub fn read_bluetooth_snapshot() -> Result<BluetoothSnapshot, BluetoothProviderError> {
    let adapter = bluetoothctl(&["show"])?;
    let field = |name: &str| adapter.lines().find_map(|line| {
        let (key, value) = line.trim().split_once(':')?;
        (key.trim() == name).then(|| value.trim().to_owned())
    });
    let powered = field("Powered").map(|value| match value.as_str() {
        "yes" => Some(true),
        "no" => Some(false),
        _ => None,
    }).flatten();
    let discovering = field("Discovering").map(|value| match value.as_str() {
        "yes" => Some(true),
        "no" => Some(false),
        _ => None,
    }).flatten();
    let devices = bluetoothctl(&["devices", "Paired"])?;
    let paired_devices = devices.lines().filter_map(|line| {
        let text = line.trim();
        text.strip_prefix("Device ").map(|value| value.to_owned())
    }).collect();
    Ok(BluetoothSnapshot {
        adapter_name: field("Alias"),
        address: field("Controller"),
        powered,
        discovering,
        paired_devices,
    })
}

/// Power the adapter and verify actual state after the command.
pub fn set_bluetooth_power(enabled: bool) -> Result<BluetoothSnapshot, BluetoothProviderError> {
    let command = if enabled { "on" } else { "off" };
    let _ = bluetoothctl(&["power", command])?;
    read_bluetooth_snapshot()
}
