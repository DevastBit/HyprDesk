use std::{fs, io, path::{Path, PathBuf}, time::{SystemTime, UNIX_EPOCH}};
use thiserror::Error;

#[derive(Debug, Error)]
pub enum ConfigError {
    #[error("Hyprland config file not found; checked: {0}")]
    NotFound(String),
    #[error("failed to read/write config: {0}")]
    Io(#[from] io::Error),
    #[error("config contains invalid UTF-8")]
    Utf8(#[from] std::string::FromUtf8Error),
    #[error("config path has no parent directory")]
    NoParent,
}

#[derive(Debug, Clone)]
pub struct ConfigFile {
    pub path: PathBuf,
    pub content: String,
}

impl ConfigFile {
    pub fn discover() -> Result<Self, ConfigError> {
        let candidates = [
            std::env::var_os("XDG_CONFIG_HOME").map(PathBuf::from).map(|p| p.join("hypr").join("hyprland.conf")),
            std::env::var_os("HOME").map(PathBuf::from).map(|p| p.join(".config").join("hypr").join("hyprland.conf")),
        ];
        for path in candidates.into_iter().flatten() {
            if path.is_file() {
                let content = fs::read_to_string(&path)?;
                return Ok(Self { path, content });
            }
        }
        Err(ConfigError::NotFound("XDG_CONFIG_HOME/hypr/hyprland.conf and ~/.config/hypr/hyprland.conf".into()))
    }

    pub fn read(path: impl Into<PathBuf>) -> Result<Self, ConfigError> {
        let path = path.into();
        let content = fs::read_to_string(&path)?;
        Ok(Self { path, content })
    }

    pub fn validate_syntax(&self) -> Result<(), ConfigError> {
        if self.content.contains('\0') {
            return Err(ConfigError::Io(io::Error::new(io::ErrorKind::InvalidData, "NUL byte in config")));
        }
        Ok(())
    }

    pub fn save_with_backup(&self, new_content: &str) -> Result<PathBuf, ConfigError> {
        if new_content.contains('\0') { return Err(ConfigError::Io(io::Error::new(io::ErrorKind::InvalidData, "NUL byte in proposed config"))); }
        let parent = self.path.parent().ok_or(ConfigError::NoParent)?;
        fs::create_dir_all(parent)?;
        let stamp = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs();
        let backup = self.path.with_extension(format!("conf.hyprdesk-backup-{stamp}"));
        if self.path.exists() {
            fs::copy(&self.path, &backup)?;
        }
        let tmp = self.path.with_extension("conf.hyprdesk-tmp");
        fs::write(&tmp, new_content)?;
        fs::rename(&tmp, &self.path)?;
        Ok(backup)
    }
}

pub fn path_is_within(path: &Path, root: &Path) -> bool {
    path.canonicalize().ok().zip(root.canonicalize().ok()).is_some_and(|(p, r)| p.starts_with(r))
}
