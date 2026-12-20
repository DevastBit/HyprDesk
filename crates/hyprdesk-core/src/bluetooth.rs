//! BlueZ bluetoothctl adapter status and power control.

use std::process::Command;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BluetoothSnapshot {
    pub adapter_name: Option<String>,
    pub address: Option<String>,
    pub powered: Option<bool>,
    pub discovering: Option<bool>,
    pub paired_devices: Vec<String>,
    pub known_devices: Vec<String>,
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
    let field = |name: &str| {
        adapter.lines().find_map(|line| {
            let (key, value) = line.trim().split_once(':')?;
            (key.trim() == name).then(|| value.trim().to_owned())
        })
    };
    let powered = field("Powered").and_then(|value| match value.as_str() {
        "yes" => Some(true),
        "no" => Some(false),
        _ => None,
    });
    let discovering = field("Discovering")
        .map(|value| match value.as_str() {
            "yes" => Some(true),
            "no" => Some(false),
            _ => None,
        })
        .flatten();
    let devices = bluetoothctl(&["devices", "Paired"])?;
    let all_devices = bluetoothctl(&["devices"])?;
    let known_devices: Vec<String> = all_devices
        .lines()
        .filter_map(|line| {
            let text = line.trim();
            text.strip_prefix("Device ").map(|value| value.to_owned())
        })
        .collect();
    let paired_devices = devices
        .lines()
        .filter_map(|line| {
            let text = line.trim();
            text.strip_prefix("Device ").map(|value| value.to_owned())
        })
        .collect();
    Ok(BluetoothSnapshot {
        adapter_name: field("Alias"),
        address: field("Controller"),
        powered,
        discovering,
        paired_devices,
        known_devices,
    })
}

/// Power the adapter and verify actual state after the command.
pub fn set_bluetooth_power(enabled: bool) -> Result<BluetoothSnapshot, BluetoothProviderError> {
    let command = if enabled { "on" } else { "off" };
    let _ = bluetoothctl(&["power", command])?;
    read_bluetooth_snapshot()
}

fn validate_device_address(address: &str) -> Result<(), BluetoothProviderError> {
    let parts: Vec<_> = address.split(':').collect();
    if parts.len() != 6
        || parts
            .iter()
            .any(|part| part.len() != 2 || !part.chars().all(|ch| ch.is_ascii_hexdigit()))
    {
        return Err(BluetoothProviderError::InvalidOutput(
            "Bluetooth device address must be six hexadecimal octets".to_owned(),
        ));
    }
    Ok(())
}

/// Connect or disconnect a known Bluetooth device using its validated hardware address.
/// The address is passed as one argument, never interpolated into a shell command.
pub fn set_bluetooth_device_connection(
    address: &str,
    connected: bool,
) -> Result<BluetoothSnapshot, BluetoothProviderError> {
    validate_device_address(address)?;
    let action = if connected { "connect" } else { "disconnect" };
    let output = Command::new("bluetoothctl")
        .args([action, address])
        .output()
        .map_err(|error| BluetoothProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(BluetoothProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    read_bluetooth_snapshot()
}

/// Enable or disable BlueZ discovery and return the refreshed adapter/device snapshot.
pub fn set_bluetooth_discovery(enabled: bool) -> Result<BluetoothSnapshot, BluetoothProviderError> {
    let action = if enabled { "on" } else { "off" };
    let output = Command::new("bluetoothctl")
        .args(["scan", action])
        .output()
        .map_err(|error| BluetoothProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(BluetoothProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    read_bluetooth_snapshot()
}

#[cfg(test)]
mod device_address_tests {
    use super::*;

    #[test]
    fn bluetooth_addresses_require_six_hex_octets() {
        assert!(validate_device_address("AA:BB:CC:11:22:33").is_ok());
        assert!(validate_device_address("AA:BB:CC:11:22:3Z").is_err());
        assert!(validate_device_address("AA:BB:CC:11:22").is_err());
        assert!(validate_device_address("AA:BB:CC:11:22:33; power off").is_err());
    }
}

/// Remove a paired/known device from BlueZ using its validated hardware address.
/// The operation is confirmed by reading the adapter/device inventory again.
pub fn forget_bluetooth_device(address: &str) -> Result<BluetoothSnapshot, BluetoothProviderError> {
    validate_device_address(address)?;
    let output = Command::new("bluetoothctl")
        .args(["remove", address])
        .output()
        .map_err(|error| BluetoothProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(BluetoothProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    let snapshot = read_bluetooth_snapshot()?;
    if snapshot
        .paired_devices
        .iter()
        .any(|device| device.split_whitespace().next() == Some(address))
    {
        return Err(BluetoothProviderError::CommandFailed(
            "BlueZ completed remove but the device remains paired".to_owned(),
        ));
    }
    Ok(snapshot)
}

#[cfg(test)]
mod forget_validation_tests {
    use super::*;

    #[test]
    fn forget_rejects_invalid_address_before_provider_call() {
        assert!(forget_bluetooth_device("not-an-address").is_err());
        assert!(forget_bluetooth_device("AA:BB:CC:DD:EE:FF; remove *").is_err());
    }
}
