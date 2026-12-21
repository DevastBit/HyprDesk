use std::{
    fs, io,
    path::{Path, PathBuf},
    time::{SystemTime, UNIX_EPOCH},
};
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
        let candidates = config_home.map(|p| {
            [
                p.join("hypr").join("hyprland.lua"),
                p.join("hypr").join("hyprland.conf"),
            ]
        });
        if let Some(paths) = candidates {
            for path in paths {
                if path.is_file() {
                    let content = fs::read_to_string(&path)?;
                    return Ok(Self { path, content });
                }
            }
        }
        Err(ConfigError::NotFound(
            "XDG_CONFIG_HOME/hypr/hyprland.lua|conf and ~/.config/hypr/hyprland.lua|conf".into(),
        ))
    }

    pub fn read(path: impl Into<PathBuf>) -> Result<Self, ConfigError> {
        let path = path.into();
        let content = fs::read_to_string(&path)?;
        Ok(Self { path, content })
    }

    pub fn validate_syntax(&self) -> Result<(), ConfigError> {
        if self.content.contains('\0') {
            return Err(ConfigError::Io(io::Error::new(
                io::ErrorKind::InvalidData,
                "NUL byte in config",
            )));
        }
        Ok(())
    }

    pub fn save_with_backup(&self, new_content: &str) -> Result<PathBuf, ConfigError> {
        if new_content.contains('\0') {
            return Err(ConfigError::Io(io::Error::new(
                io::ErrorKind::InvalidData,
                "NUL byte in proposed config",
            )));
        }
        // Resolve symlinks before the atomic rename. Replacing the link itself
        // would silently detach common dotfile-managed Hyprland configurations.
        let write_path = self.path.canonicalize()?;
        // Compare current on-disk bytes with the snapshot to avoid clobbering edits made elsewhere.
        let current = fs::read_to_string(&write_path)?;
        if current != self.content {
            return Err(ConfigError::ConcurrentModification);
        }
        let parent = write_path.parent().ok_or(ConfigError::NoParent)?;
        let stamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_nanos();
        let backup = write_path.with_extension(format!("backup-{stamp}"));
        fs::copy(&write_path, &backup)?;
        let metadata = fs::metadata(&write_path)?;
        let tmp = write_path.with_extension(format!("hyprdesk-tmp-{stamp}"));
        let write_result = (|| -> Result<(), io::Error> {
            use std::io::Write;
            let mut file = fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(&tmp)?;
            file.write_all(new_content.as_bytes())?;
            file.sync_all()?;
            fs::set_permissions(&tmp, metadata.permissions())?;
            fs::rename(&tmp, &write_path)?;
            if let Ok(dir) = fs::File::open(parent) {
                let _ = dir.sync_all();
            }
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
    path.canonicalize()
        .ok()
        .zip(root.canonicalize().ok())
        .is_some_and(|(p, r)| p.starts_with(r))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    fn temp_config(name: &str, contents: &str) -> PathBuf {
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_nanos();
        let dir = std::env::temp_dir().join(format!("hyprdesk-{name}-{nonce}"));
        fs::create_dir_all(&dir).expect("create test directory");
        let path = dir.join("hyprland.lua");
        fs::write(&path, contents).expect("write test config");
        path
    }

    #[test]
    fn rejects_nul_in_proposed_content_without_touching_file() {
        let path = temp_config("nul", "original");
        let config = ConfigFile::read(&path).expect("read config");
        assert!(config.save_with_backup("bad\0content").is_err());
        assert_eq!(fs::read_to_string(&path).unwrap(), "original");
    }

    #[test]
    fn refuses_to_overwrite_concurrent_external_edits() {
        let path = temp_config("concurrent", "snapshot");
        let config = ConfigFile::read(&path).expect("read config");
        fs::write(&path, "external change").expect("simulate external edit");
        assert!(matches!(
            config.save_with_backup("new content"),
            Err(ConfigError::ConcurrentModification)
        ));
        assert_eq!(fs::read_to_string(&path).unwrap(), "external change");
    }

    #[test]
    fn saves_new_content_and_preserves_original_in_backup() {
        let path = temp_config("backup", "before");
        let config = ConfigFile::read(&path).expect("read config");
        let backup = config.save_with_backup("after").expect("save config");
        assert_eq!(fs::read_to_string(&path).unwrap(), "after");
        assert_eq!(fs::read_to_string(backup).unwrap(), "before");
    }

    #[test]
    fn atomic_save_preserves_symlink_and_writes_to_target() {
        use std::os::unix::fs::symlink;
        let config_path = temp_config("symlink", "before");
        let dir = config_path.parent().unwrap().to_path_buf();
        fs::remove_file(&config_path).expect("remove temporary config");
        let target = dir.join("real-hyprland.lua");
        fs::write(&target, "before").expect("create target");
        let link = dir.join("hyprland.lua");
        symlink(&target, &link).expect("create config symlink");
        let config = ConfigFile::read(&link).expect("read symlink config");
        let backup = config
            .save_with_backup("after")
            .expect("atomic write target");
        assert!(
            fs::symlink_metadata(&link)
                .expect("link metadata")
                .file_type()
                .is_symlink()
        );
        assert_eq!(fs::read_to_string(&target).unwrap(), "after");
        assert_eq!(fs::read_to_string(backup).unwrap(), "before");
    }

    #[test]
    fn syntax_validation_rejects_nul_bytes() {
        let path = temp_config("validate", "safe");
        let mut config = ConfigFile::read(path).expect("read config");
        config.content.push('\0');
        assert!(config.validate_syntax().is_err());
    }
}
