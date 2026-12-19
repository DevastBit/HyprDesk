use crate::{ConfigError, ConfigFile, HyprlandIpc, IpcError};
use std::{process::Command, time::Duration};
use thiserror::Error;

#[derive(Debug, Error)]
pub enum ApplyError {
    #[error(transparent)]
    Config(#[from] ConfigError),
    #[error(transparent)]
    Ipc(#[from] IpcError),
    #[error("hyprctl reload failed: {0}")]
    Reload(String),
    #[error("post-reload verification failed; previous config restored. Details: {0}")]
    Verification(String),
}

#[derive(Debug, Clone)]
pub struct ApplyReport {
    pub backup_path: std::path::PathBuf,
    pub reload_output: String,
    pub verified: bool,
}

pub fn apply_config(path: &str, new_content: &str) -> Result<ApplyReport, ApplyError> {
    let config = ConfigFile::read(path)?;
    config.validate_syntax()?;
    let backup = config.save_with_backup(new_content)?;
    let reload = Command::new("hyprctl").arg("reload").output();
    let reload = match reload {
        Ok(out) if out.status.success() => String::from_utf8_lossy(&out.stdout).trim().to_owned(),
        Ok(out) => {
            let _ = std::fs::copy(&backup, &config.path);
            let _ = Command::new("hyprctl").arg("reload").output();
            return Err(ApplyError::Reload(String::from_utf8_lossy(&out.stderr).trim().to_owned()));
        }
        Err(e) => {
            let _ = std::fs::copy(&backup, &config.path);
            return Err(ApplyError::Reload(e.to_string()));
        }
    };

    std::thread::sleep(Duration::from_millis(250));
    let verified = HyprlandIpc::discover().and_then(|ipc| ipc.version()).is_ok();
    if !verified {
        let _ = std::fs::copy(&backup, &config.path);
        let _ = Command::new("hyprctl").arg("reload").output();
        return Err(ApplyError::Verification("Hyprland IPC did not respond after reload".into()));
    }
    Ok(ApplyReport { backup_path: backup, reload_output: reload, verified })
}
