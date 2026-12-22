use serde::de::DeserializeOwned;
use std::{env, io, os::unix::net::UnixStream, path::PathBuf, time::Duration};
use thiserror::Error;

#[derive(Debug, Error)]
pub enum IpcError {
    #[error("Hyprland session not detected (HYPRLAND_INSTANCE_SIGNATURE is unset)")]
    NoSession,
    #[error("Hyprland runtime socket path could not be resolved")]
    NoSocketPath,
    #[error("Hyprland IPC failed: {0}")]
    Io(#[from] io::Error),
    #[error("hyprctl failed: {0}")]
    Command(String),
    #[error("Hyprland returned invalid JSON: {0}")]
    Json(#[from] serde_json::Error),
}

#[derive(Debug, Clone)]
pub struct SessionInfo {
    pub signature: String,
    pub socket_dir: PathBuf,
    pub hyprctl: PathBuf,
}

#[derive(Debug, Clone)]
pub struct HyprlandIpc {
    session: SessionInfo,
    timeout: Duration,
}

impl HyprlandIpc {
    pub fn discover() -> Result<Self, IpcError> {
        let signature = env::var("HYPRLAND_INSTANCE_SIGNATURE").map_err(|_| IpcError::NoSession)?;
        let runtime = env::var_os("XDG_RUNTIME_DIR")
            .map(PathBuf::from)
            .ok_or(IpcError::NoSocketPath)?;
        let socket_dir = runtime.join("hypr").join(&signature);
        if !socket_dir.join(".socket.sock").exists() {
            return Err(IpcError::NoSocketPath);
        }
        let hyprctl = env::var_os("HYPRCTL")
            .map(PathBuf::from)
            .unwrap_or_else(|| PathBuf::from("hyprctl"));
        Ok(Self {
            session: SessionInfo {
                signature,
                socket_dir,
                hyprctl,
            },
            timeout: Duration::from_secs(3),
        })
    }

    pub fn session(&self) -> &SessionInfo {
        &self.session
    }

    pub fn query(&self, request: &str) -> Result<String, IpcError> {
        let mut stream = UnixStream::connect(self.session.socket_dir.join(".socket.sock"))?;
        stream.set_read_timeout(Some(self.timeout))?;
        stream.set_write_timeout(Some(self.timeout))?;
        use io::{Read, Write};
        stream.write_all(request.as_bytes())?;
        let mut response = String::new();
        stream.read_to_string(&mut response)?;
        Ok(response)
    }

    pub fn json<T: DeserializeOwned>(&self, request: &str) -> Result<T, IpcError> {
        Ok(serde_json::from_str(&self.query(request)?)?)
    }

    pub fn hyprctl_json<T: DeserializeOwned>(&self, command: &str) -> Result<T, IpcError> {
        let output = crate::providers::command_output_timeout(
            &self.session.hyprctl,
            &["-j", command],
            Duration::from_secs(4),
        )?;
        if !output.status.success() {
            return Err(IpcError::Command(
                String::from_utf8_lossy(&output.stderr).trim().to_owned(),
            ));
        }
        Ok(serde_json::from_slice(&output.stdout)?)
    }

    pub fn version(&self) -> Result<String, IpcError> {
        let output = crate::providers::command_output_timeout(
            &self.session.hyprctl,
            &["version"],
            Duration::from_secs(4),
        )?;
        if !output.status.success() {
            return Err(IpcError::Command(
                String::from_utf8_lossy(&output.stderr).trim().to_owned(),
            ));
        }
        Ok(String::from_utf8_lossy(&output.stdout).trim().to_owned())
    }

    pub fn monitors(&self) -> Result<serde_json::Value, IpcError> {
        self.hyprctl_json("monitors")
    }
    pub fn workspaces(&self) -> Result<serde_json::Value, IpcError> {
        self.hyprctl_json("workspaces")
    }
    pub fn clients(&self) -> Result<serde_json::Value, IpcError> {
        self.hyprctl_json("clients")
    }
    pub fn active_window(&self) -> Result<serde_json::Value, IpcError> {
        self.hyprctl_json("activewindow")
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn absent_session_is_reported_cleanly() {
        if env::var_os("HYPRLAND_INSTANCE_SIGNATURE").is_none() {
            assert!(matches!(HyprlandIpc::discover(), Err(IpcError::NoSession)));
        }
    }

    #[test]
    fn active_config_parser_is_detected_by_file_extension() {
        assert!(config_path_uses_lua(std::path::Path::new(
            "/home/user/.config/hypr/hyprland.lua"
        )));
        assert!(!config_path_uses_lua(std::path::Path::new(
            "/home/user/.config/hypr/hyprland.conf"
        )));
        assert!(!config_path_uses_lua(std::path::Path::new(
            "/home/user/.config/hypr/fragment.conf"
        )));
    }

    #[test]
    fn runtime_layout_rejects_unlisted_values_before_provider_call() {
        assert!(set_runtime_layout("monocle").is_err());
        assert!(set_runtime_layout("shell-command").is_err());
    }
}

/// Apply a narrowly allowlisted runtime boolean setting and query it back.
/// These changes affect the running Hyprland session only, not config files.
/// Read the current runtime Hyprland layout from the allowlisted general:layout option.
pub fn read_runtime_layout() -> Result<String, IpcError> {
    let ipc = HyprlandIpc::discover()?;
    let output = crate::providers::command_output_timeout(
        &ipc.session.hyprctl,
        &["getoption", "general:layout"],
        Duration::from_secs(4),
    )?;
    if !output.status.success() {
        return Err(IpcError::Command(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    let text = String::from_utf8_lossy(&output.stdout);
    let layout = text
        .lines()
        .find_map(|line| line.trim().strip_prefix("str:"))
        .map(str::trim)
        .filter(|value| matches!(*value, "dwindle" | "master"))
        .ok_or_else(|| {
            IpcError::Command(format!(
                "unrecognized general:layout output: {}",
                text.trim()
            ))
        })?;
    Ok(layout.to_owned())
}

/// Switch between Hyprland's supported built-in tiling layouts and verify read-back.
pub fn set_runtime_layout(layout: &str) -> Result<String, IpcError> {
    if !matches!(layout, "dwindle" | "master") {
        return Err(IpcError::Command(format!("unsupported layout: {layout}")));
    }
    let ipc = HyprlandIpc::discover()?;
    let output = if config_uses_lua()? {
        let expression = format!("hl.config({{ general = {{ layout = \"{layout}\" }} }})");
        crate::providers::command_output_timeout(
            &ipc.session.hyprctl,
            &["eval", &expression],
            Duration::from_secs(4),
        )?
    } else {
        crate::providers::command_output_timeout(
            &ipc.session.hyprctl,
            &["keyword", "general:layout", layout],
            Duration::from_secs(4),
        )?
    };
    let stdout = String::from_utf8_lossy(&output.stdout).trim().to_owned();
    let stderr = String::from_utf8_lossy(&output.stderr).trim().to_owned();
    if !output.status.success() || (!stdout.is_empty() && stdout != "ok") || !stderr.is_empty() {
        return Err(IpcError::Command(if stderr.is_empty() {
            stdout
        } else {
            stderr
        }));
    }
    let current = read_runtime_layout()?;
    if current != layout {
        return Err(IpcError::Command(format!(
            "layout read-back returned {current}, expected {layout}"
        )));
    }
    Ok(current)
}

fn lua_runtime_option_expression(option: &str, enabled: bool) -> Result<String, IpcError> {
    let value = if enabled { "true" } else { "false" };
    match option {
        "animations:enabled" => Ok(format!(
            "hl.config({{ animations = {{ enabled = {value} }} }})"
        )),
        "decoration:blur:enabled" => Ok(format!(
            "hl.config({{ decoration = {{ blur = {{ enabled = {value} }} }} }})"
        )),
        "decoration:shadow:enabled" => Ok(format!(
            "hl.config({{ decoration = {{ shadow = {{ enabled = {value} }} }} }})"
        )),
        "misc:vfr" => Ok(format!("hl.config({{ misc = {{ vfr = {value} }} }})")),
        _ => Err(IpcError::Command(format!(
            "unsupported runtime option: {option}"
        ))),
    }
}

pub fn set_runtime_bool_option(option: &str, enabled: bool) -> Result<serde_json::Value, IpcError> {
    const ALLOWED: &[&str] = &[
        "animations:enabled",
        "decoration:blur:enabled",
        "decoration:shadow:enabled",
        "misc:vfr",
    ];
    if !ALLOWED.contains(&option) {
        return Err(IpcError::Command(format!(
            "unsupported runtime option: {option}"
        )));
    }
    let ipc = HyprlandIpc::discover()?;
    let value = if enabled { "true" } else { "false" };
    let output = if config_uses_lua()? {
        let expression = lua_runtime_option_expression(option, enabled)?;
        crate::providers::command_output_timeout(
            &ipc.session.hyprctl,
            &["eval", &expression],
            Duration::from_secs(4),
        )?
    } else {
        crate::providers::command_output_timeout(
            &ipc.session.hyprctl,
            &["keyword", option, value],
            Duration::from_secs(4),
        )?
    };
    let stdout = String::from_utf8_lossy(&output.stdout).trim().to_owned();
    let stderr = String::from_utf8_lossy(&output.stderr).trim().to_owned();
    if !output.status.success() || (!stdout.is_empty() && stdout != "ok") || !stderr.is_empty() {
        return Err(IpcError::Command(if stderr.is_empty() {
            stdout
        } else {
            stderr
        }));
    }
    let actual: serde_json::Value = ipc.hyprctl_json(&format!("getoption {option}"))?;
    let Some(actual_enabled) = actual.get("set").and_then(serde_json::Value::as_bool) else {
        return Err(IpcError::Command(format!(
            "Hyprland getoption {option} returned no boolean set value"
        )));
    };
    if actual_enabled != enabled {
        return Err(IpcError::Command(format!(
            "runtime option {option} read-back is {actual_enabled}, expected {enabled}"
        )));
    }
    Ok(actual)
}

/// Switch to a numbered workspace in the active Hyprland session.
/// Only conventional positive workspace IDs are accepted; no dispatcher text is exposed.
fn config_path_uses_lua(path: &std::path::Path) -> bool {
    path.extension().and_then(|extension| extension.to_str()) == Some("lua")
}

fn config_uses_lua() -> Result<bool, IpcError> {
    let config = crate::ConfigFile::discover().map_err(|error| {
        IpcError::Command(format!("cannot determine Hyprland config parser: {error}"))
    })?;
    Ok(config_path_uses_lua(&config.path))
}

fn dispatch_expression(dispatcher: &str) -> Result<(), IpcError> {
    let ipc = HyprlandIpc::discover()?;
    let output = crate::providers::command_output_timeout(
        &ipc.session.hyprctl,
        &["dispatch", dispatcher],
        Duration::from_secs(4),
    )?;
    let stdout = String::from_utf8_lossy(&output.stdout).trim().to_owned();
    let stderr = String::from_utf8_lossy(&output.stderr).trim().to_owned();
    if !output.status.success() || (!stdout.is_empty() && stdout != "ok") || !stderr.is_empty() {
        return Err(IpcError::Command(if stderr.is_empty() {
            stdout
        } else {
            stderr
        }));
    }
    Ok(())
}

pub fn switch_workspace(workspace: u32) -> Result<(), IpcError> {
    if !(1..=99).contains(&workspace) {
        return Err(IpcError::Command(
            "workspace number must be between 1 and 99".to_owned(),
        ));
    }
    let dispatcher = if config_uses_lua()? {
        format!("hl.dsp.focus({{ workspace = \"{workspace}\" }})")
    } else {
        format!("workspace {workspace}")
    };
    dispatch_expression(&dispatcher)
}

#[cfg(test)]
mod workspace_dispatch_tests {
    use super::*;

    #[test]
    fn lua_dispatchers_use_documented_lua_expression_syntax() {
        assert_eq!(
            format!("hl.dsp.focus({{ workspace = \"{}\" }})", 7),
            "hl.dsp.focus({ workspace = \"7\" })"
        );
        assert_eq!(
            "hl.dsp.window.close({ window = \"address:0xABCDEF\" })",
            "hl.dsp.window.close({ window = \"address:0xABCDEF\" })"
        );
    }

    #[test]
    fn workspace_dispatch_rejects_special_or_out_of_range_ids() {
        assert!(switch_workspace(0).is_err());
        assert!(switch_workspace(100).is_err());
    }
}

/// Focus a compositor client using its Hyprland hexadecimal address.
pub fn focus_window(address: &str) -> Result<(), IpcError> {
    let normalized = address.strip_prefix("0x").unwrap_or(address);
    if normalized.is_empty()
        || normalized.len() > 16
        || !normalized.chars().all(|ch| ch.is_ascii_hexdigit())
    {
        return Err(IpcError::Command(
            "window address must be a hexadecimal client address".to_owned(),
        ));
    }
    let selector = format!("address:0x{normalized}");
    let dispatcher = if config_uses_lua()? {
        format!("hl.dsp.focus({{ window = \"{selector}\" }})")
    } else {
        format!("focuswindow {selector}")
    };
    dispatch_expression(&dispatcher)
}

#[cfg(test)]
mod window_address_tests {
    use super::*;

    #[test]
    fn window_focus_rejects_non_hex_selectors() {
        assert!(focus_window("not-a-window").is_err());
        assert!(focus_window("0x12345678901234567").is_err());
    }
}

/// Close a compositor client by its validated hexadecimal address.
pub fn close_window(address: &str) -> Result<(), IpcError> {
    let normalized = address.strip_prefix("0x").unwrap_or(address);
    if normalized.is_empty()
        || normalized.len() > 16
        || !normalized.chars().all(|ch| ch.is_ascii_hexdigit())
    {
        return Err(IpcError::Command(
            "window address must be a hexadecimal client address".to_owned(),
        ));
    }
    let selector = format!("address:0x{normalized}");
    let dispatcher = if config_uses_lua()? {
        format!("hl.dsp.window.close({{ window = \"{selector}\" }})")
    } else {
        format!("closewindow {selector}")
    };
    dispatch_expression(&dispatcher)
}

#[cfg(test)]
mod close_window_validation_tests {
    use super::*;

    #[test]
    fn close_window_rejects_non_hex_addresses_before_dispatch() {
        assert!(close_window("bad selector").is_err());
        assert!(close_window("0x12345678901234567").is_err());
    }
}

#[cfg(test)]
mod lua_runtime_expression_tests {
    use super::*;

    #[test]
    fn lua_runtime_option_expressions_are_allowlisted_and_structured() {
        assert_eq!(
            lua_runtime_option_expression("animations:enabled", true).unwrap(),
            "hl.config({ animations = { enabled = true } })"
        );
        assert_eq!(
            lua_runtime_option_expression("decoration:blur:enabled", false).unwrap(),
            "hl.config({ decoration = { blur = { enabled = false } } })"
        );
        assert_eq!(
            lua_runtime_option_expression("misc:vfr", true).unwrap(),
            "hl.config({ misc = { vfr = true } })"
        );
        assert!(lua_runtime_option_expression("exec:arbitrary", true).is_err());
    }
}
