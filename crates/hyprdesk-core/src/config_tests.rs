use crate::{ConfigError, ConfigFile};
use std::{
    fs,
    path::PathBuf,
    time::{SystemTime, UNIX_EPOCH},
};

struct TestFile {
    dir: PathBuf,
    path: PathBuf,
}

impl TestFile {
    fn new(contents: &str) -> Self {
        let stamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("system clock")
            .as_nanos();
        let dir = std::env::temp_dir().join(format!("hyprdesk-config-test-{stamp}"));
        fs::create_dir_all(&dir).expect("create temp dir");
        let path = dir.join("hyprland.lua");
        fs::write(&path, contents).expect("write initial config");
        Self { dir, path }
    }
}

impl Drop for TestFile {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.dir);
    }
}

#[test]
fn read_returns_path_and_snapshot() {
    let file = TestFile::new("monitor = 1\n");
    let config = ConfigFile::read(&file.path).expect("read config");

    assert_eq!(config.path, file.path);
    assert_eq!(config.content, "monitor = 1\n");
}

#[test]
fn save_creates_backup_and_replaces_contents() {
    let file = TestFile::new("old config\n");
    let config = ConfigFile::read(&file.path).expect("read config");

    let backup = config
        .save_with_backup("new config\n")
        .expect("save config");

    assert_eq!(
        fs::read_to_string(&file.path).expect("read updated file"),
        "new config\n"
    );
    assert_eq!(
        fs::read_to_string(backup).expect("read backup"),
        "old config\n"
    );
}

#[test]
fn save_refuses_to_overwrite_concurrent_external_edit() {
    let file = TestFile::new("snapshot\n");
    let config = ConfigFile::read(&file.path).expect("read config");
    fs::write(&file.path, "external edit\n").expect("external update");

    let error = config
        .save_with_backup("HyprDesk edit\n")
        .expect_err("must refuse conflict");

    assert!(matches!(error, ConfigError::ConcurrentModification));
    assert_eq!(
        fs::read_to_string(&file.path).expect("read file"),
        "external edit\n"
    );
}

#[test]
fn save_rejects_nul_without_touching_original() {
    let file = TestFile::new("valid config\n");
    let config = ConfigFile::read(&file.path).expect("read config");

    let error = config
        .save_with_backup("invalid\0config")
        .expect_err("NUL must be rejected");

    assert!(matches!(error, ConfigError::Io(_)));
    assert_eq!(
        fs::read_to_string(&file.path).expect("read original"),
        "valid config\n"
    );
}

#[cfg(unix)]
#[test]
fn save_preserves_file_mode() {
    use std::os::unix::fs::PermissionsExt;

    let file = TestFile::new("original\n");
    fs::set_permissions(&file.path, fs::Permissions::from_mode(0o640)).expect("set mode");
    let config = ConfigFile::read(&file.path).expect("read config");

    config
        .save_with_backup("replacement\n")
        .expect("save config");

    let mode = fs::metadata(&file.path)
        .expect("metadata")
        .permissions()
        .mode()
        & 0o777;
    assert_eq!(mode, 0o640);
}
