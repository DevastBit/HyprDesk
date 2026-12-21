//! BlueZ bluetoothctl adapter status and power control.

use std::{process::{Command, Stdio}, thread, time::{Duration, Instant}};

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BluetoothDevice {
    pub address: String,
    pub name: String,
    pub paired: bool,
    pub connected: bool,
    pub trusted: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BluetoothSnapshot {
    pub adapter_name: Option<String>,
    pub address: Option<String>,
    pub powered: Option<bool>,
    pub discovering: Option<bool>,
    pub paired_devices: Vec<String>,
    pub known_devices: Vec<String>,
    pub device_inventory: Vec<BluetoothDevice>,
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
    let output = super::providers::command_output_timeout("bluetoothctl", args, Duration::from_secs(4))
        .map_err(|error| BluetoothProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(BluetoothProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    String::from_utf8(output.stdout)
        .map_err(|error| BluetoothProviderError::InvalidOutput(error.to_string()))
}

/// Parse BlueZ's explicit Connected property. Unknown/missing output is not
/// treated as connected, preventing the UI from showing an unverified state.
fn parse_device_entry(line: &str) -> Option<(String, String)> {
    let device = line.trim().strip_prefix("Device ")?;
    let mut fields = device.split_whitespace();
    let address = fields.next()?.to_owned();
    validate_device_address(&address).ok()?;
    let name = fields.collect::<Vec<_>>().join(" ");
    Some((address, name))
}

fn parse_connected_state(output: &str) -> bool {
    output.lines().any(|line| {
        let Some((key, value)) = line.trim().split_once(':') else {
            return false;
        };
        key.trim() == "Connected" && value.trim() == "yes"
    })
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
        .and_then(|value| match value.as_str() {
            "yes" => Some(true),
            "no" => Some(false),
            _ => None,
        });
    let devices = bluetoothctl(&["devices", "Paired"])?;
    let all_devices = bluetoothctl(&["devices"])?;
    let paired_addresses: std::collections::HashSet<String> = devices
        .lines()
         .filter_map(parse_device_entry)
        .map(|(address, _)| address)
        .collect();
    let device_inventory: Vec<BluetoothDevice> = all_devices
        .lines()
         .filter_map(parse_device_entry)
        .filter_map(|(address, name)| {
            let paired = paired_addresses.contains(&address);
            let info = if paired {
                bluetoothctl(&["info", &address]).unwrap_or_default()
            } else {
                String::new()
            };
            let connected = parse_connected_state(&info);
            let trusted = info.lines().any(|line| {
                line.trim().split_once(':').is_some_and(|(key, value)| {
                    key.trim() == "Trusted" && value.trim() == "yes"
                })
            });
            Some(BluetoothDevice {
                address,
                name,
                paired,
                connected,
                trusted,
            })
        })
        .collect();
    let known_devices: Vec<String> = device_inventory
        .iter()
        .map(|device| format!("{} {}", device.address, device.name))
        .collect();
    let paired_devices: Vec<String> = device_inventory
        .iter()
        .filter(|device| device.paired)
        .map(|device| format!(
            "{} {} · {}",
            device.address,
            device.name,
            if device.connected { "Connected" } else { "Paired, not connected" }
        ))
        .collect();
    Ok(BluetoothSnapshot {
        adapter_name: field("Alias"),
        address: field("Controller"),
        powered,
        discovering,
        paired_devices,
        known_devices,
        device_inventory,
    })
}

/// Power the adapter and verify actual state after the command.
pub fn set_bluetooth_power(enabled: bool) -> Result<BluetoothSnapshot, BluetoothProviderError> {
    let command = if enabled { "on" } else { "off" };
    let _ = bluetoothctl(&["power", command])?;
    let snapshot = read_bluetooth_snapshot()?;
    if snapshot.powered != Some(enabled) {
        return Err(BluetoothProviderError::CommandFailed(format!(
            "BlueZ power command returned but read-back is {:?}, expected {enabled}",
            snapshot.powered
        )));
    }
    Ok(snapshot)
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
    let info = bluetoothctl(&["info", address])?;
    let actual_connected = parse_connected_state(&info);
    if actual_connected != connected {
        return Err(BluetoothProviderError::CommandFailed(format!(
            "BlueZ action returned but read-back says device connected={actual_connected}, expected {connected}"
        )));
    }
    read_bluetooth_snapshot()
}

/// Pair a discovered device through BlueZ's system agent and verify the paired inventory.
/// The validated address is passed as a single argument, never through a shell.
pub fn pair_bluetooth_device(address: &str) -> Result<BluetoothSnapshot, BluetoothProviderError> {
    validate_device_address(address)?;
    let output = Command::new("bluetoothctl")
        .args(["pair", address])
        .output()
        .map_err(|error| BluetoothProviderError::CommandFailed(error.to_string()))?;
    if !output.status.success() {
        return Err(BluetoothProviderError::CommandFailed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    let snapshot = read_bluetooth_snapshot()?;
    if !snapshot
        .paired_devices
        .iter()
        .any(|device| device.split_whitespace().next() == Some(address))
    {
        return Err(BluetoothProviderError::CommandFailed(
            "BlueZ pair command returned but the device is not listed as paired".to_owned(),
        ));
    }
    Ok(snapshot)
}

/// Enable or disable BlueZ discovery and return the refreshed adapter/device snapshot.
pub fn set_bluetooth_discovery(enabled: bool) -> Result<BluetoothSnapshot, BluetoothProviderError> {
    let action = if enabled { "on" } else { "off" };
    let mut child = Command::new("bluetoothctl")
        .args(["scan", action])
        .stdout(Stdio::null())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|error| BluetoothProviderError::CommandFailed(error.to_string()))?;
    let deadline = Instant::now() + Duration::from_secs(8);
    loop {
        match child.try_wait() {
            Ok(Some(status)) if status.success() => break,
            Ok(Some(_)) => {
                let output = child.wait_with_output()
                    .map_err(|error| BluetoothProviderError::CommandFailed(error.to_string()))?;
                return Err(BluetoothProviderError::CommandFailed(
                    String::from_utf8_lossy(&output.stderr).trim().to_owned(),
                ));
            }
            Ok(None) if Instant::now() < deadline => thread::sleep(Duration::from_millis(100)),
            Ok(None) => {
                let _ = child.kill();
                let _ = child.wait();
                return Err(BluetoothProviderError::CommandFailed(
                    "bluetoothctl scan command exceeded the 8-second startup timeout; discovery may continue in BlueZ".to_owned(),
                ));
            }
            Err(error) => {
                let _ = child.kill();
                let _ = child.wait();
                return Err(BluetoothProviderError::CommandFailed(error.to_string()));
            }
        }
    }
    read_bluetooth_snapshot()
}

#[cfg(test)]
mod device_address_tests {
    use super::*;

    #[test]
    fn device_parser_keeps_address_and_name_as_separate_fields() {
        assert_eq!(
            parse_device_entry("Device AA:BB:CC:11:22:33 Studio Headphones"),
            Some(("AA:BB:CC:11:22:33".to_owned(), "Studio Headphones".to_owned()))
        );
        assert_eq!(parse_device_entry("Device not-a-mac Speaker"), None);
        assert_eq!(parse_device_entry("No paired devices"), None);
    }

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
mod pair_validation_tests {
    use super::*;

    #[test]
    fn pairing_rejects_invalid_address_before_provider_call() {
        assert!(pair_bluetooth_device("not-an-address").is_err());
        assert!(pair_bluetooth_device("AA:BB:CC:DD:EE:FF; pair *").is_err());
    }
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

#[cfg(test)]
mod connected_state_tests {
    use super::*;

    #[test]
    fn connected_state_requires_explicit_yes() {
        assert!(parse_connected_state(
            "Device AA:BB:CC:DD:EE:FF\n	Connected: yes\n"
        ));
        assert!(!parse_connected_state(
            "Device AA:BB:CC:DD:EE:FF\n	Connected: no\n"
        ));
        assert!(!parse_connected_state(
            "Device AA:BB:CC:DD:EE:FF\n	Paired: yes\n"
        ));
        assert!(!parse_connected_state("unexpected bluetoothctl output"));
    }

    #[test]
    fn connected_state_is_case_sensitive_to_blue_z_property() {
        assert!(!parse_connected_state("connected: yes"));
        assert!(!parse_connected_state("Connected: YES"));
    }
}
