//! Runtime capability discovery for optional Linux desktop/system providers.
//!
//! This module only detects interfaces and binaries; it does not claim that
//! their presence guarantees hardware support or grants mutation privileges.

use std::os::unix::fs::PermissionsExt;
use std::{
    env,
    ffi::OsStr,
    io::{self, Read},
    path::Path,
    process::{Command, Output, Stdio},
    thread,
    time::{Duration, Instant},
};

/// Run an argv-safe optional provider command with a bounded wait.
/// Pipe readers run on dedicated threads so a full output pipe cannot block
/// the child while the timeout supervisor is waiting.
pub fn command_output_timeout(
    program: impl AsRef<OsStr>,
    args: &[&str],
    timeout: Duration,
) -> io::Result<Output> {
    let program_name = program.as_ref().to_string_lossy().into_owned();
    let mut child = Command::new(program.as_ref())
        .args(args)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;
    let mut stdout = child
        .stdout
        .take()
        .ok_or_else(|| io::Error::other("missing provider stdout pipe"))?;
    let mut stderr = child
        .stderr
        .take()
        .ok_or_else(|| io::Error::other("missing provider stderr pipe"))?;
    let stdout_reader = thread::spawn(move || {
        let mut bytes = Vec::new();
        stdout.read_to_end(&mut bytes).map(|_| bytes)
    });
    let stderr_reader = thread::spawn(move || {
        let mut bytes = Vec::new();
        stderr.read_to_end(&mut bytes).map(|_| bytes)
    });
    let deadline = Instant::now() + timeout;
    let status = loop {
        match child.try_wait() {
            Ok(Some(status)) => break status,
            Ok(None) if Instant::now() < deadline => thread::sleep(Duration::from_millis(20)),
            Ok(None) => {
                let _ = child.kill();
                let _ = child.wait();
                let _ = stdout_reader.join();
                let _ = stderr_reader.join();
                return Err(io::Error::new(
                    io::ErrorKind::TimedOut,
                    format!(
                        "{} exceeded {} ms timeout",
                        program_name,
                        timeout.as_millis()
                    ),
                ));
            }
            Err(error) => {
                let _ = child.kill();
                let _ = child.wait();
                let _ = stdout_reader.join();
                let _ = stderr_reader.join();
                return Err(error);
            }
        }
    };
    let stdout = stdout_reader
        .join()
        .map_err(|_| io::Error::other("provider stdout reader panicked"))??;
    let stderr = stderr_reader
        .join()
        .map_err(|_| io::Error::other("provider stderr reader panicked"))??;
    Ok(Output {
        status,
        stdout,
        stderr,
    })
}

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
    use std::time::Duration;

    #[test]
    fn command_timeout_kills_a_stuck_child() {
        let result = command_output_timeout("sleep", &["2"], Duration::from_millis(50));
        assert_eq!(result.unwrap_err().kind(), io::ErrorKind::TimedOut);
    }

    #[test]
    fn command_output_captures_stdout_and_stderr_without_shell_in_app_api() {
        let output =
            command_output_timeout("printf", &["provider-ok"], Duration::from_secs(1)).unwrap();
        assert!(output.status.success());
        assert_eq!(String::from_utf8_lossy(&output.stdout), "provider-ok");
    }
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
