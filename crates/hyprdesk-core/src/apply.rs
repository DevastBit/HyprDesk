use crate::{ConfigError, ConfigFile, HyprlandIpc, IpcError};
use std::time::Duration;
use thiserror::Error;

#[derive(Debug, Error)]
pub enum ApplyError {
    #[error(transparent)]
    Config(#[from] ConfigError),
    #[error(transparent)]
    Ipc(#[from] IpcError),
    #[error("hyprctl reload failed: {0}; rollback: {1}")]
    ReloadRollback(String, String),
    #[error("post-reload verification failed: {0}; rollback: {1}")]
    VerificationRollback(String, String),
}

#[derive(Debug, Clone)]
pub struct ApplyReport {
    pub backup_path: std::path::PathBuf,
    pub reload_output: String,
    pub verified: bool,
}

fn rollback(config: &ConfigFile, backup: &std::path::Path) -> Result<(), String> {
    std::fs::copy(backup, &config.path).map_err(|e| format!("backup restore failed: {e}"))?;
    let reload =
        crate::providers::command_output_timeout("hyprctl", &["reload"], Duration::from_secs(5))
            .map_err(|e| format!("rollback reload could not start: {e}"))?;
    if !reload.status.success() {
        return Err(format!(
            "backup restored but rollback reload failed: {}",
            String::from_utf8_lossy(&reload.stderr).trim()
        ));
    }
    crate::validate_config(&config.path)
        .map_err(|error| format!("backup restored but rollback configerrors failed: {error}"))?;
    HyprlandIpc::discover()
        .and_then(|ipc| ipc.version())
        .map_err(|error| {
            format!("backup restored but rollback IPC verification failed: {error}")
        })?;
    Ok(())
}

fn post_reload_is_verified(
    ipc_verified: bool,
    config_validation: &Result<String, crate::ValidationError>,
) -> bool {
    ipc_verified && config_validation.is_ok()
}

pub fn apply_config(path: &str, new_content: &str) -> Result<ApplyReport, ApplyError> {
    let config = ConfigFile::read(path)?;
    config.validate_syntax()?;
    let backup = config.save_with_backup(new_content)?;
    let reload =
        crate::providers::command_output_timeout("hyprctl", &["reload"], Duration::from_secs(5));
    let reload = match reload {
        Ok(out) if out.status.success() => String::from_utf8_lossy(&out.stdout).trim().to_owned(),
        Ok(out) => {
            let detail = String::from_utf8_lossy(&out.stderr).trim().to_owned();
            let rollback_result = rollback(&config, &backup)
                .err()
                .unwrap_or_else(|| "restored and reloaded successfully".into());
            return Err(ApplyError::ReloadRollback(detail, rollback_result));
        }
        Err(e) => {
            let rollback_result = rollback(&config, &backup)
                .err()
                .unwrap_or_else(|| "restored and reloaded successfully".into());
            return Err(ApplyError::ReloadRollback(e.to_string(), rollback_result));
        }
    };

    std::thread::sleep(Duration::from_millis(250));
    let ipc_verified = HyprlandIpc::discover()
        .and_then(|ipc| ipc.version())
        .is_ok();
    let config_validation = crate::validate_config(&config.path);
    let verified = post_reload_is_verified(ipc_verified, &config_validation);
    if !verified {
        let validation_detail = config_validation
            .err()
            .map(|error| error.to_string())
            .unwrap_or_else(|| "Hyprland IPC did not respond after reload".to_owned());
        let detail = if ipc_verified {
            format!("post-reload configerrors rejected the config: {validation_detail}")
        } else {
            format!("Hyprland IPC did not respond after reload; configerrors: {validation_detail}")
        };
        let rollback_result = rollback(&config, &backup)
            .err()
            .unwrap_or_else(|| "restored and reloaded successfully".into());
        return Err(ApplyError::VerificationRollback(detail, rollback_result));
    }
    Ok(ApplyReport {
        backup_path: backup,
        reload_output: reload,
        verified,
    })
}

#[cfg(test)]
mod verification_tests {
    use super::post_reload_is_verified;
    use crate::ValidationError;

    #[test]
    fn reload_verification_requires_both_live_ipc_and_clean_configerrors() {
        assert!(post_reload_is_verified(true, &Ok(String::new())));
        assert!(!post_reload_is_verified(false, &Ok(String::new())));
        assert!(!post_reload_is_verified(
            true,
            &Err(ValidationError::Failed("parse error".to_owned()))
        ));
        assert!(!post_reload_is_verified(
            false,
            &Err(ValidationError::Failed("parse error".to_owned()))
        ));
    }
}
