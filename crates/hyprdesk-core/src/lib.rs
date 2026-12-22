pub mod ipc;
pub use ipc::{
    HyprlandIpc, IpcError, SessionInfo, close_window, focus_window, read_runtime_layout,
    set_runtime_bool_option, set_runtime_layout, switch_workspace,
};
pub mod config;
pub use config::{ConfigError, ConfigFile};
pub mod apply;
pub use apply::{ApplyError, ApplyReport, apply_config};
pub mod events;
pub use events::{EventError, EventStream, HyprlandEvent, requires_state_refresh};
pub mod validation;
pub use validation::{ValidationError, validate_config};

#[cfg(test)]
mod config_tests;

pub mod system;
pub use system::{
    BatterySnapshot, CpuSnapshot, DiskSnapshot, GpuSnapshot, HostReadError, HostSnapshot,
    MemorySnapshot, NetworkSnapshot, ProcessSnapshot, read_batteries, read_cpu,
    read_cpu_temperature_celsius, read_disk_snapshot, read_gpu_snapshots, read_host_snapshot,
    read_memory, read_network_snapshot, read_processes, read_uptime,
};

pub mod providers;
pub use providers::{ProviderCapabilities, discover_provider_capabilities};

pub mod network;
pub use network::{
    NetworkDevice, NetworkProviderError, SavedConnection, WifiNetwork, WifiSnapshot,
    activate_saved_connection, deactivate_saved_connection, read_network_devices,
    read_saved_connections, read_wifi_snapshot, set_wifi_radio,
};

pub mod bluetooth;
pub use bluetooth::{
    BluetoothDevice, BluetoothProviderError, BluetoothSnapshot, forget_bluetooth_device,
    pair_bluetooth_device, read_bluetooth_snapshot, set_bluetooth_device_connection,
    set_bluetooth_discovery, set_bluetooth_power,
};

pub mod audio;
pub use audio::{
    AudioDevice, AudioProviderError, AudioSnapshot, parse_audio_devices, read_audio_devices,
    read_default_audio, read_default_audio_source, set_default_audio_device,
    set_default_audio_mute, set_default_audio_source, set_default_audio_source_mute,
    set_default_audio_volume,
};

pub mod media;
pub use media::{MediaProviderError, MediaSnapshot, media_transport, read_media_snapshot};

pub mod brightness;
pub use brightness::{
    BrightnessProviderError, BrightnessSnapshot, read_backlight_brightness,
    set_backlight_brightness,
};

pub mod noctalia;
pub use noctalia::{
    NoctaliaProviderError, NoctaliaThemeSnapshot, read_noctalia_dnd, read_noctalia_theme,
    set_noctalia_dnd, set_noctalia_theme_mode,
};

pub mod time;
pub use time::{TimeProviderError, TimeSnapshot, read_time_snapshot, set_ntp_enabled};

pub mod overview;
