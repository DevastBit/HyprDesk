//! Runtime capability discovery for optional Linux desktop/system providers.
//!
//! This module only detects interfaces and binaries; it does not claim that
//! their presence guarantees hardware support or grants mutation privileges.

use std::os::unix::fs::PermissionsExt;
use std::{env, path::Path};

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ProviderCapabilities {
    pub network_manager_cli: bool,
    pub bluez_cli: bool,
    pub pipewire_cli: bool,
    pub pulse_audio_cli: bool,
    pub mpris_player_cli: bool,
    pub upower_cli: bool,
    pub systemd_cli: bool,
    pub brightness_cli: bool,
    pub system_bus_socket: bool,
    pub user_bus_socket: bool,
}

fn executable_exists(name: &str) -> bool {
    let Some(path) = env::var_os("PATH") else {
        return false;
    };
    env::split_paths(&path).any(|directory| {
        let candidate = directory.join(name);
        candidate
            .metadata()
            .map(|metadata| metadata.is_file() && metadata.permissions().mode() & 0o111 != 0)
            .unwrap_or(false)
    })
}

/// Detect optional provider command-line interfaces and common D-Bus sockets.
/// This is capability discovery only; provider APIs must still query service
/// state and verify actions before displaying controls as functional.
pub fn discover_provider_capabilities() -> ProviderCapabilities {
    ProviderCapabilities {
        network_manager_cli: executable_exists("nmcli"),
        bluez_cli: executable_exists("bluetoothctl"),
        pipewire_cli: executable_exists("wpctl"),
        pulse_audio_cli: executable_exists("pactl"),
        mpris_player_cli: executable_exists("playerctl"),
        upower_cli: executable_exists("upower"),
        systemd_cli: executable_exists("systemctl"),
        brightness_cli: executable_exists("brightnessctl"),
        system_bus_socket: Path::new("/run/dbus/system_bus_socket").exists(),
        user_bus_socket: env::var_os("DBUS_SESSION_BUS_ADDRESS").is_some()
            || Path::new("/run/user").exists(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn discovery_is_a_stable_capability_record() {
        let capabilities = discover_provider_capabilities();
        // Discovery must be safe and deterministic in shape even on minimal CI.
        let _ = capabilities.network_manager_cli;
        let _ = capabilities.bluez_cli;
        let _ = capabilities.pipewire_cli;
        let _ = capabilities.pulse_audio_cli;
        let _ = capabilities.mpris_player_cli;
        let _ = capabilities.upower_cli;
        let _ = capabilities.systemd_cli;
        let _ = capabilities.brightness_cli;
        let _ = capabilities.system_bus_socket;
        let _ = capabilities.user_bus_socket;
    }
}
