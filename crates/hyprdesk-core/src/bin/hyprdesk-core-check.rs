use hyprdesk_core::{ConfigFile, HyprlandIpc};
fn main() {
    println!("HyprDesk core diagnostics");
    match HyprlandIpc::discover() {
        Ok(ipc) => {
            println!("Hyprland session: detected ({})", ipc.session().signature);
            match ipc.version() {
                Ok(v) => println!("Version: {}", v),
                Err(e) => println!("Version query: {}", e),
            }
            for (name, result) in [
                ("monitors", ipc.monitors()),
                ("workspaces", ipc.workspaces()),
                ("clients", ipc.clients()),
                ("activewindow", ipc.active_window()),
            ] {
                match result {
                    Ok(value) => {
                        println!("{}: OK ({} entries/data)", name, value.to_string().len())
                    }
                    Err(e) => println!("{}: unavailable ({})", name, e),
                }
            }
        }
        Err(e) => println!("Hyprland IPC: unavailable ({})", e),
    }
    match ConfigFile::discover() {
        Ok(config) => println!(
            "Config: {} ({} bytes)",
            config.path.display(),
            config.content.len()
        ),
        Err(e) => println!("Config discovery: {}", e),
    }
}
