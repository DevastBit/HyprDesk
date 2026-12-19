pub mod ipc;
pub use ipc::{HyprlandIpc, IpcError, SessionInfo};
pub mod config;
pub use config::{ConfigError, ConfigFile};
