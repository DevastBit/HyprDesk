use std::{path::Path, time::Duration};
use thiserror::Error;

#[derive(Debug, Error)]
pub enum ValidationError {
    #[error("config file does not exist: {0}")]
    Missing(String),
    #[error("hyprctl config validation failed: {0}")]
    Failed(String),
    #[error("could not launch hyprctl: {0}")]
    Io(#[from] std::io::Error),
}

pub fn validate_config(path: impl AsRef<Path>) -> Result<String, ValidationError> {
    let path = path.as_ref();
    if !path.is_file() {
        return Err(ValidationError::Missing(path.display().to_string()));
    }
    let output = crate::providers::command_output_timeout(
        "hyprctl",
        &["configerrors"],
        Duration::from_secs(5),
    )?;
    if !output.status.success() {
        return Err(ValidationError::Failed(
            String::from_utf8_lossy(&output.stderr).trim().to_owned(),
        ));
    }
    let report = String::from_utf8_lossy(&output.stdout).trim().to_owned();
    if report.is_empty() || report == "no errors" || report == "No errors" {
        Ok(report)
    } else {
        Err(ValidationError::Failed(report))
    }
}
