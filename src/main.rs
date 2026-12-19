use gtk::prelude::*;
use gtk::{Application, ApplicationWindow, Box as GtkBox, Button, CssProvider, Label, Orientation, Separator, Stack, StackSidebar};
use std::{fs, path::PathBuf, sync::{Arc, Mutex}};
use hyprdesk_core::HyprlandIpc;

const APP_ID: &str = "dev.devastbit.HyprDesk";
const CSS_DARK: &str = "/dev/devastbit/hyprdesk/style.css";
const CSS_LIGHT: &str = "/dev/devastbit/hyprdesk/style-light.css";

fn label(text: &str, class: &str) -> Label {
    let widget = Label::new(Some(text));
    widget.add_css_class(class);
    widget.set_xalign(0.0);
    widget
}

fn card(title: &str, subtitle: &str, glyph: &str) -> GtkBox {
    let panel = GtkBox::new(Orientation::Vertical, 12);
    panel.add_css_class("glass-card");
    let head = GtkBox::new(Orientation::Horizontal, 12);
    let icon = Label::new(Some(glyph));
    icon.add_css_class("card-glyph");
    let text = GtkBox::new(Orientation::Vertical, 5);
    text.append(&label(title, "card-title"));
    text.append(&label(subtitle, "muted"));
    head.append(&icon);
    head.append(&text);
    panel.append(&head);
    panel
}

fn theme_path() -> PathBuf {
    std::env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from(std::env::var_os("HOME").unwrap_or_default()).join(".config"))
        .join("hyprdesk/theme")
}

fn load_theme() -> bool {
    fs::read_to_string(theme_path()).map(|s| s.trim() == "light").unwrap_or(false)
}

fn save_theme(light: bool) {
    let path = theme_path();
    if let Some(parent) = path.parent() { let _ = fs::create_dir_all(parent); }
    let _ = fs::write(path, if light { "light\n" } else { "dark\n" });
}

fn apply_theme(root: &GtkBox, provider: &CssProvider, light: bool) {
    root.remove_css_class("theme-light");
    root.remove_css_class("theme-dark");
    root.add_css_class(if light { "theme-light" } else { "theme-dark" });
    provider.load_from_resource(if light { CSS_LIGHT } else { CSS_DARK });
    save_theme(light);
}

fn build_ui(app: &Application) {
    let window = ApplicationWindow::builder()
        .application(app).title("HyprDesk")
        .default_width(1120).default_height(760)
        .build();
    window.add_css_class("hyprdesk-window");

    let provider = CssProvider::new();
    provider.load_from_resource(CSS_DARK);
    gtk::style_context_add_provider_for_display(
        &gtk::gdk::Display::default().expect("GTK display unavailable"),
        &provider, gtk::STYLE_PROVIDER_PRIORITY_APPLICATION,
    );

    let root = GtkBox::new(Orientation::Horizontal, 0);
    root.add_css_class("app-shell");
    let sidebar = GtkBox::new(Orientation::Vertical, 7);
    sidebar.add_css_class("sidebar");
    sidebar.set_width_request(218);
    let brand = GtkBox::new(Orientation::Horizontal, 10);
    let mark = Label::new(Some("✦")); mark.add_css_class("brand-mark");
    brand.append(&mark); brand.append(&label("HyprDesk", "brand-name"));
    sidebar.append(&brand);
    sidebar.append(&label("WORKSPACE", "section-label"));

    let stack = Stack::builder().hexpand(true).vexpand(true).transition_type(gtk::StackTransitionType::Crossfade).transition_duration(140).build();
    let nav = StackSidebar::builder().stack(&stack).build();
    nav.add_css_class("navigation");
    sidebar.append(&nav);
    let footer = GtkBox::new(Orientation::Horizontal, 8);
    footer.add_css_class("profile-chip");
    footer.append(&Label::new(Some("◉")));
    footer.append(&label("Hyprland companion", "muted"));
    sidebar.append(&footer);

    let home = GtkBox::new(Orientation::Vertical, 22);
    home.add_css_class("page");
    let top = GtkBox::new(Orientation::Horizontal, 10);
    top.append(&label("DESKTOP OVERVIEW", "eyebrow"));
    let fill = GtkBox::new(Orientation::Horizontal, 0); fill.set_hexpand(true); top.append(&fill);
    let detected = std::env::var_os("HYPRLAND_INSTANCE_SIGNATURE").is_some();
    let status = Label::new(Some(if detected { "●  Hyprland session detected" } else { "○  Hyprland not detected" }));
    status.add_css_class(if detected { "status-pill" } else { "status-pill warning" });
    top.append(&status);
    home.append(&top);
    let hero = GtkBox::new(Orientation::Vertical, 8); hero.add_css_class("hero");
    hero.append(&label("Your desktop, in flow.", "hero-title"));
    hero.append(&label("A calm place to tune your Hyprland workspace.", "hero-subtitle"));
    home.append(&hero);
    let live_state = label("Hyprland live state: loading…", "muted");
    home.append(&live_state);
    home.append(&label("Workspace", "section-title"));
    let row = GtkBox::new(Orientation::Horizontal, 14); row.add_css_class("card-row");
    for (t,d,g) in [("Appearance","Theme and visual preferences","◐"),("Windows","Window behavior and rules","▣"),("Workspaces","Workspace layout and navigation","▦")] {
        let c=card(t,d,g); c.set_hexpand(true); row.append(&c);
    }
    home.append(&row);
    home.append(&label("Quick access", "section-title"));
    let row2=GtkBox::new(Orientation::Horizontal,14); row2.add_css_class("card-row");
    for (t,d,g) in [("Keybinds","Keyboard shortcuts","⌨"),("Input","Keyboard and pointer options","⌑"),("System","Optional service integrations","⚙")] {
        let c=card(t,d,g); c.set_hexpand(true); row2.append(&c);
    }
    home.append(&row2);
    let note=card("Built for Hyprland + Noctalia","A lightweight companion. It does not replace your shell or compositor.","✧");
    home.append(&note);
    stack.add_titled(&home, Some("home"), "⌂  Home");

    let themes=GtkBox::new(Orientation::Vertical,20); themes.add_css_class("page");
    themes.append(&label("Theme Studio","page-title"));
    themes.append(&label("Choose the app's appearance. Your choice is saved in ~/.config/hyprdesk/theme.","muted"));
    let theme_row=GtkBox::new(Orientation::Horizontal,14); theme_row.add_css_class("card-row");
    let dark=card("Fluid Glass · Dark","Graphite surfaces with lavender and aqua accents","◐");
    let light=card("Fluid Glass · Light","Bright surfaces with cool tinted highlights","☼");
    dark.set_hexpand(true); light.set_hexpand(true); theme_row.append(&dark); theme_row.append(&light);
    themes.append(&theme_row);
    let toggle=Button::with_label("Toggle light / dark appearance"); toggle.add_css_class("primary-button");
    themes.append(&toggle);
    stack.add_titled(&themes, Some("themes"), "◈  Theme Studio");

    for (name,title,desc) in [
        ("windows","Window Studio","Window management controls will be enabled after the Hyprland IPC adapter is implemented."),
        ("keys","Keybinds","Shortcut editor is planned. No configuration is modified in this UI milestone."),
        ("workspaces","Workspaces","Workspace data and controls require the live Hyprland IPC adapter."),
        ("settings","Settings","HyprDesk UI preference is stored locally. System integrations are detected and reported, never simulated."),
    ] {
        let page=GtkBox::new(Orientation::Vertical,18); page.add_css_class("page");
        page.append(&label(title,"page-title"));
        let message=card("Integration pending",desc,"ⓘ"); page.append(&message);
        stack.add_titled(&page,Some(name),title);
    }

    let content=GtkBox::new(Orientation::Vertical,0); content.add_css_class("main-content"); content.set_hexpand(true);
    let header=GtkBox::new(Orientation::Horizontal,10); header.add_css_class("topbar");
    header.append(&label("HYPRDESK  /  GTK4", "eyebrow"));
    let spacer=GtkBox::new(Orientation::Horizontal,0); spacer.set_hexpand(true); header.append(&spacer);
    let theme_button=Button::with_label("☼"); theme_button.add_css_class("icon-button");
    header.append(&theme_button);
    content.append(&header); content.append(&stack);
    root.append(&sidebar); let sep=Separator::new(Orientation::Vertical); sep.add_css_class("shell-separator"); root.append(&sep); root.append(&content);
    window.set_child(Some(&root));

    let initial=load_theme();
    apply_theme(&root,&provider,initial);
    let root_clone=root.clone(); let provider_clone=provider.clone();
    toggle.connect_clicked(move |_| {
        let light=root_clone.has_css_class("theme-light");
        apply_theme(&root_clone,&provider_clone,!light);
    });
    let root_clone=root.clone(); let provider_clone=provider.clone();
    theme_button.connect_clicked(move |_| {
        let light=root_clone.has_css_class("theme-light");
        apply_theme(&root_clone,&provider_clone,!light);
    });
    // Keep the event socket reader off the GTK thread. On relevant compositor
    // events, refresh the compact live-state summary; reconnect after disconnects.
    let live_result = Arc::new(Mutex::new(String::from("Hyprland live state: connecting…")));
    let worker_result = Arc::clone(&live_result);
    std::thread::spawn(move || {
        use hyprdesk_core::{EventStream, HyprlandEvent};
        use std::time::Duration;

        loop {
            match HyprlandIpc::discover() {
                Ok(ipc) => match EventStream::connect(&ipc) {
                    Ok(mut stream) => {
                        if let Ok(mut value) = worker_result.lock() {
                            *value = "Hyprland event stream connected · waiting for updates".to_owned();
                        }
                        loop {
                            match stream.next_event() {
                                Ok(Some(line)) => {
                                    let Some(event) = HyprlandEvent::parse(&line) else { continue };
                                    let refresh = matches!(
                                        event.name.as_str(),
                                        "workspace" | "workspacev2" | "focusedmon" | "focusedmonv2"
                                            | "activewindow" | "activewindowv2" | "openwindow"
                                            | "closewindow" | "movewindow" | "movewindowv2"
                                            | "monitoradded" | "monitoraddedv2" | "monitorremoved"
                                            | "monitorremovedv2" | "configreloaded"
                                    );
                                    if !refresh {
                                        continue;
                                    }
                                    let summary = match (ipc.monitors(), ipc.workspaces(), ipc.clients()) {
                                        (Ok(m), Ok(w), Ok(c)) => format!(
                                            "Live · {} monitor(s) · {} workspace(s) · {} window(s) · event: {}",
                                            m.as_array().map_or(0, Vec::len),
                                            w.as_array().map_or(0, Vec::len),
                                            c.as_array().map_or(0, Vec::len),
                                            event.name
                                        ),
                                        (Err(e), _, _) | (_, Err(e), _) | (_, _, Err(e)) =>
                                            format!("Hyprland refresh failed: {e}"),
                                    };
                                    if let Ok(mut value) = worker_result.lock() {
                                        *value = summary;
                                    }
                                }
                                Ok(None) => break,
                                Err(e) => {
                                    if let Ok(mut value) = worker_result.lock() {
                                        *value = format!("Hyprland event stream lost: {e} · reconnecting");
                                    }
                                    break;
                                }
                            }
                        }
                    }
                    Err(e) => {
                        if let Ok(mut value) = worker_result.lock() {
                            *value = format!("Hyprland event socket unavailable: {e} · retrying");
                        }
                    }
                },
                Err(e) => {
                    if let Ok(mut value) = worker_result.lock() {
                        *value = format!("Hyprland unavailable: {e} · retrying");
                    }
                }
            }
            std::thread::sleep(Duration::from_secs(2));
        }
    });
    let label_for_update = live_state.clone();
    glib::timeout_add_seconds_local(1, move || {
        if let Ok(value) = live_result.lock() {
            label_for_update.set_text(&value);
        }
        glib::ControlFlow::Continue
    });
    window.present();
}

fn main() {
    gio::resources_register_include!("hyprdesk.gresource").expect("HyprDesk UI resources missing");
    let app=Application::builder().application_id(APP_ID).build();
    app.connect_activate(build_ui);
    app.run();
}
