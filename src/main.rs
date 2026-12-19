use gtk::prelude::*;
use gtk::{Application, ApplicationWindow, Box as GtkBox, Button, CssProvider, Label, Orientation, Separator};

const APP_ID: &str = "dev.devastbit.HyprDesk";

fn label(text: &str, class: &str) -> Label {
    let widget = Label::new(Some(text));
    widget.add_css_class(class);
    widget.set_xalign(0.0);
    widget
}

fn glass_card(title: &str, subtitle: &str, icon: &str) -> GtkBox {
    let card = GtkBox::new(Orientation::Vertical, 12);
    card.add_css_class("glass-card");
    let head = GtkBox::new(Orientation::Horizontal, 10);
    let glyph = Label::new(Some(icon));
    glyph.add_css_class("card-glyph");
    let texts = GtkBox::new(Orientation::Vertical, 4);
    texts.append(&label(title, "card-title"));
    texts.append(&label(subtitle, "muted"));
    head.append(&glyph);
    head.append(&texts);
    card.append(&head);
    card
}

fn nav_button(text: &str, active: bool) -> Button {
    let button = Button::with_label(text);
    button.add_css_class("nav-button");\n    button.set_halign(gtk::Align::Fill);\n    button.set_hexpand(true);\n    button.set_focus_on_click(false);
    if active { button.add_css_class("active"); }
    button
}

fn build_ui(app: &Application) {
    let window = ApplicationWindow::builder()
        .application(app)
        .title("HyprDesk")
        .default_width(1120)
        .default_height(760)
        .build();
    window.add_css_class("hyprdesk-window");

    let root = GtkBox::new(Orientation::Horizontal, 0);
    root.add_css_class("app-shell");

    let sidebar = GtkBox::new(Orientation::Vertical, 6);
    sidebar.add_css_class("sidebar");
    sidebar.set_width_request(208);\n    sidebar.set_spacing(5);
    let brand = GtkBox::new(Orientation::Horizontal, 10);
    let mark = Label::new(Some("✦"));
    mark.add_css_class("brand-mark");
    brand.append(&mark);
    brand.append(&label("HyprDesk", "brand-name"));
    sidebar.append(&brand);
    let workspace_label = label("WORKSPACE", "section-label");\n    workspace_label.set_margin_top(12);\n    sidebar.append(&workspace_label);
    for (name, active) in [("⌂   Home", true), ("◈   Theme Studio", false), ("▣   Window Studio", false), ("⌨   Keybinds", false), ("▦   Workspaces", false), ("⚙   Settings", false)] {
        sidebar.append(&nav_button(name, active));
    }
    let spacer = GtkBox::new(Orientation::Vertical, 0);
    spacer.set_vexpand(true);
    sidebar.append(&spacer);
    let profile = GtkBox::new(Orientation::Horizontal, 8);
    profile.add_css_class("profile-chip");
    profile.append(&Label::new(Some("◉")));
    profile.append(&label("Hyprland session", "muted"));
    sidebar.append(&profile);

    let content = GtkBox::new(Orientation::Vertical, 22);
    content.add_css_class("main-content");
    content.set_hexpand(true);
    let top = GtkBox::new(Orientation::Horizontal, 10);
    top.add_css_class("topbar");
    top.append(&label("Good afternoon", "eyebrow"));
    let top_spacer = GtkBox::new(Orientation::Horizontal, 0);
    top_spacer.set_hexpand(true);
    top.append(&top_spacer);
    let status_text = if std::env::var_os("HYPRLAND_INSTANCE_SIGNATURE").is_some() { "●  Hyprland session detected" } else { "○  Hyprland not detected" };
    let status = Label::new(Some(status_text));
    status.add_css_class("status-pill");
    top.append(&status);
    let theme = Button::with_label("☼");
    theme.add_css_class("icon-button");
    top.append(&theme);
    content.append(&top);

    let hero = GtkBox::new(Orientation::Vertical, 8);
    hero.add_css_class("hero");
    hero.append(&label("Your desktop, in flow.", "hero-title"));
    hero.append(&label("A calm place to tune your Hyprland workspace.", "hero-subtitle"));
    content.append(&hero);

    let section = GtkBox::new(Orientation::Horizontal, 8);
    section.append(&label("Overview", "section-title"));
    let section_spacer = GtkBox::new(Orientation::Horizontal, 0);
    section_spacer.set_hexpand(true);
    section.append(&section_spacer);
    section.append(&label("Live system data will appear here", "muted"));
    content.append(&section);

    let grid = GtkBox::new(Orientation::Horizontal, 14);
    grid.add_css_class("card-row");
    for (title, desc, glyph) in [
        ("Appearance", "Fluid glass · Dark theme", "◐"),
        ("Workspaces", "Workspace overview", "▦"),
        ("Windows", "Window rules & focus", "▣"),
    ] {
        let card = glass_card(title, desc, glyph);
        card.set_hexpand(true);
        grid.append(&card);
    }
    content.append(&grid);

    let section2 = label("Quick controls", "section-title");
    content.append(&section2);
    let controls = GtkBox::new(Orientation::Horizontal, 14);
    controls.add_css_class("card-row");
    for (title, desc, glyph) in [
        ("Audio", "Output and microphone", "♫"),
        ("Network", "Connection status", "⌁"),
        ("Bluetooth", "Devices and pairing", "ᛒ"),
    ] {
        let card = glass_card(title, desc, glyph);
        card.set_hexpand(true);
        controls.append(&card);
    }
    content.append(&controls);

    let bottom = glass_card("Design language", "Soft translucency, subtle highlights, rounded surfaces and restrained motion inspired by FluidWin.", "✧");
    content.append(&bottom);

    root.append(&sidebar);
    let separator = Separator::new(Orientation::Vertical);
    separator.add_css_class("shell-separator");
    root.append(&separator);
    root.append(&content);
    window.set_child(Some(&root));

    let provider = CssProvider::new();
    provider.load_from_path(concat!(env!("CARGO_MANIFEST_DIR"), "/data/style.css"));
    gtk::style_context_add_provider_for_display(
        &gtk::gdk::Display::default().expect("GTK display unavailable"),
        &provider,
        gtk::STYLE_PROVIDER_PRIORITY_APPLICATION,
    );

    window.present();
}

fn main() {
    let app = Application::builder().application_id(APP_ID).build();
    app.connect_activate(build_ui);
    app.run();
}
