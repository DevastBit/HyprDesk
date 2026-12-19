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
    #[error("config changed on disk since it was read; refusing to overwrite")]
    ConcurrentModification,
}

#[derive(Debug, Clone)]
pub struct ConfigFile {
    pub path: PathBuf,
    pub content: String,
}

impl ConfigFile {
    pub fn discover() -> Result<Self, ConfigError> {
        // Hyprland's current default is Lua; retain legacy hyprlang support.
        let config_home = std::env::var_os("XDG_CONFIG_HOME")
            .map(PathBuf::from)
            .or_else(|| std::env::var_os("HOME").map(|h| PathBuf::from(h).join(".config")));
        let candidates = config_home.map(|p| [
            p.join("hypr").join("hyprland.lua"),
            p.join("hypr").join("hyprland.conf"),
        ]);
        if let Some(paths) = candidates {
            for path in paths {
                if path.is_file() {
                    let content = fs::read_to_string(&path)?;
                    return Ok(Self { path, content });
                }
            }
        }
        Err(ConfigError::NotFound("XDG_CONFIG_HOME/hypr/hyprland.lua|conf and ~/.config/hypr/hyprland.lua|conf".into()))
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
        if new_content.contains('\0') {
            return Err(ConfigError::Io(io::Error::new(io::ErrorKind::InvalidData, "NUL byte in proposed config")));
        }
        // Compare current on-disk bytes with the snapshot to avoid clobbering edits made elsewhere.
        let current = fs::read_to_string(&self.path)?;
        if current != self.content {
            return Err(ConfigError::ConcurrentModification);
        }
        let parent = self.path.parent().ok_or(ConfigError::NoParent)?;
        let stamp = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_nanos();
        let backup = self.path.with_extension(format!("backup-{stamp}"));
        fs::copy(&self.path, &backup)?;
        let metadata = fs::metadata(&self.path)?;
        let tmp = self.path.with_extension(format!("hyprdesk-tmp-{stamp}"));
        let write_result = (|| -> Result<(), io::Error> {
            use std::io::Write;
            let mut file = fs::OpenOptions::new().write(true).create_new(true).open(&tmp)?;
            file.write_all(new_content.as_bytes())?;
            file.sync_all()?;
            fs::set_permissions(&tmp, metadata.permissions())?;
            fs::rename(&tmp, &self.path)?;
            if let Ok(dir) = fs::File::open(parent) { let _ = dir.sync_all(); }
            Ok(())
        })();
        if let Err(error) = write_result {
            let _ = fs::remove_file(&tmp);
            return Err(ConfigError::Io(error));
        }
        Ok(backup)
    }
}

pub fn path_is_within(path: &Path, root: &Path) -> bool {
    path.canonicalize().ok().zip(root.canonicalize().ok()).is_some_and(|(p, r)| p.starts_with(r))
}
