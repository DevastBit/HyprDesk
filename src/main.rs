extern crate gpui_kit as gpui;

use std::{
    fs,
    path::PathBuf,
    sync::mpsc::{self, Sender, TryRecvError},
    thread,
    time::Duration,
};

use gpui_kit::component::{
    ActiveTheme as _, IconName, Theme, ThemeMode, TitleBar,
    button::{Button, ButtonVariants as _},
    h_flex,
    scroll::ScrollableElement as _,
    sidebar::{
        Sidebar, SidebarCollapsible, SidebarFooter, SidebarGroup, SidebarHeader, SidebarMenu,
        SidebarMenuItem,
    },
    v_flex,
};
use gpui_kit::*;
use hyprdesk_core::{EventStream, HyprlandEvent, HyprlandIpc, requires_state_refresh};

const EVENT_UI_POLL_INTERVAL: Duration = Duration::from_millis(250);
const EVENT_RECONNECT_DELAY: Duration = Duration::from_secs(2);

#[derive(Clone, Copy, PartialEq, Eq)]
enum Page {
    Home,
    Appearance,
    Windows,
    Keybinds,
    Workspaces,
    Settings,
}

impl Page {
    fn title(self) -> &'static str {
        match self {
            Self::Home => "Desktop Overview",
            Self::Appearance => "Theme Studio",
            Self::Windows => "Window Studio",
            Self::Keybinds => "Keybinds",
            Self::Workspaces => "Workspaces",
            Self::Settings => "Settings",
        }
    }
}

#[derive(Clone)]
struct LiveSnapshot {
    connected: bool,
    status: String,
    version: String,
    monitors: Option<usize>,
    workspaces: Option<usize>,
    windows: Option<usize>,
}

impl Default for LiveSnapshot {
    fn default() -> Self {
        Self {
            connected: false,
            status: "Waiting for Hyprland IPC".to_owned(),
            version: "—".to_owned(),
            monitors: None,
            workspaces: None,
            windows: None,
        }
    }
}

fn snapshot_from_ipc(ipc: &HyprlandIpc, event: Option<&str>) -> LiveSnapshot {
    let version_result = ipc.version();
    let monitors_result = ipc.monitors();
    let workspaces_result = ipc.workspaces();
    let clients_result = ipc.clients();

    let monitors = monitors_result
        .as_ref()
        .ok()
        .and_then(|value| value.as_array().map(Vec::len));
    let workspaces = workspaces_result
        .as_ref()
        .ok()
        .and_then(|value| value.as_array().map(Vec::len));
    let windows = clients_result
        .as_ref()
        .ok()
        .and_then(|value| value.as_array().map(Vec::len));

    let unavailable = usize::from(version_result.is_err())
        + usize::from(monitors.is_none())
        + usize::from(workspaces.is_none())
        + usize::from(windows.is_none());

    let status = match (unavailable, event) {
        (0, Some(name)) => format!(
            "Live · {} monitor(s) · {} workspace(s) · {} window(s) · event: {name}",
            monitors.unwrap_or_default(),
            workspaces.unwrap_or_default(),
            windows.unwrap_or_default()
        ),
        (0, None) => format!(
            "Hyprland event stream connected · {} monitor(s) · {} workspace(s) · {} window(s)",
            monitors.unwrap_or_default(),
            workspaces.unwrap_or_default(),
            windows.unwrap_or_default()
        ),
        (_, Some(name)) => {
            format!("Event {name} received · {unavailable} IPC value(s) unavailable")
        }
        (_, None) => format!("Hyprland connected · {unavailable} IPC value(s) unavailable"),
    };

    LiveSnapshot {
        connected: true,
        status,
        version: version_result.unwrap_or_else(|error| format!("Unavailable: {error}")),
        monitors,
        workspaces,
        windows,
    }
}

fn read_live_snapshot() -> LiveSnapshot {
    match HyprlandIpc::discover() {
        Ok(ipc) => snapshot_from_ipc(&ipc, None),
        Err(error) => LiveSnapshot {
            status: format!("Hyprland unavailable: {error}"),
            ..LiveSnapshot::default()
        },
    }
}

fn publish_status(sender: &Sender<LiveSnapshot>, message: String) -> bool {
    sender
        .send(LiveSnapshot {
            connected: false,
            status: message,
            ..LiveSnapshot::default()
        })
        .is_ok()
}

fn run_event_worker(sender: Sender<LiveSnapshot>) {
    loop {
        match HyprlandIpc::discover() {
            Ok(ipc) => match EventStream::connect(&ipc) {
                Ok(mut stream) => {
                    if sender.send(snapshot_from_ipc(&ipc, None)).is_err() {
                        return;
                    }

                    loop {
                        match stream.next_event() {
                            Ok(Some(line)) => {
                                let Some(event) = HyprlandEvent::parse(&line) else {
                                    continue;
                                };

                                if !requires_state_refresh(&event.name) {
                                    continue;
                                }

                                if sender
                                    .send(snapshot_from_ipc(&ipc, Some(&event.name)))
                                    .is_err()
                                {
                                    return;
                                }
                            }
                            Ok(None) => {
                                if !publish_status(
                                    &sender,
                                    "Hyprland event stream ended · reconnecting".to_owned(),
                                ) {
                                    return;
                                }
                                break;
                            }
                            Err(error) => {
                                if !publish_status(
                                    &sender,
                                    format!("Hyprland event stream lost: {error} · reconnecting"),
                                ) {
                                    return;
                                }
                                break;
                            }
                        }
                    }
                }
                Err(error) => {
                    if !publish_status(
                        &sender,
                        format!("Hyprland event socket unavailable: {error} · retrying"),
                    ) {
                        return;
                    }
                }
            },
            Err(error) => {
                if !publish_status(&sender, format!("Hyprland unavailable: {error} · retrying")) {
                    return;
                }
            }
        }

        thread::sleep(EVENT_RECONNECT_DELAY);
    }
}

fn theme_file() -> PathBuf {
    let config_home = std::env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os("HOME").map(|home| PathBuf::from(home).join(".config")))
        .unwrap_or_else(|| PathBuf::from(".config"));
    config_home.join("hyprdesk").join("theme")
}

fn load_light_theme() -> bool {
    fs::read_to_string(theme_file())
        .map(|value| value.trim().eq_ignore_ascii_case("light"))
        .unwrap_or(false)
}

fn save_theme(light: bool) -> Result<(), String> {
    let path = theme_file();
    let parent = path
        .parent()
        .ok_or_else(|| "Invalid theme preference path".to_owned())?;
    fs::create_dir_all(parent).map_err(|error| error.to_string())?;
    fs::write(&path, if light { "light\n" } else { "dark\n" })
        .map_err(|error| format!("Could not save {}: {error}", path.display()))
}

fn metric_card(
    title: &'static str,
    value: String,
    detail: &'static str,
    cx: &Context<HyprDesk>,
) -> impl IntoElement {
    v_flex()
        .flex_1()
        .min_w_0()
        .gap_2()
        .p_4()
        .rounded(px(16.))
        .bg(cx.theme().popover)
        .border_1()
        .border_color(cx.theme().border)
        .child(
            div()
                .text_xs()
                .font_weight(FontWeight::BOLD)
                .text_color(cx.theme().muted_foreground)
                .child(title),
        )
        .child(
            div()
                .text_2xl()
                .font_weight(FontWeight::BOLD)
                .text_color(cx.theme().foreground)
                .child(value),
        )
        .child(
            div()
                .text_xs()
                .text_color(cx.theme().muted_foreground)
                .child(detail),
        )
}

fn info_panel(
    title: &'static str,
    description: &'static str,
    cx: &Context<HyprDesk>,
) -> impl IntoElement {
    v_flex()
        .flex_1()
        .gap_2()
        .p_5()
        .rounded(px(16.))
        .bg(cx.theme().popover)
        .border_1()
        .border_color(cx.theme().border)
        .child(
            div()
                .font_weight(FontWeight::SEMIBOLD)
                .text_color(cx.theme().foreground)
                .child(title),
        )
        .child(
            div()
                .text_sm()
                .text_color(cx.theme().muted_foreground)
                .child(description),
        )
}

struct HyprDesk {
    page: Page,
    light_theme: bool,
    preference_notice: String,
    snapshot: LiveSnapshot,
    _event_worker_task: Task<()>,
    _event_ui_task: Task<()>,
}

impl HyprDesk {
    fn new(cx: &mut Context<Self>, light_theme: bool) -> Self {
        let (sender, receiver) = mpsc::channel();

        let event_worker_task = cx.spawn(async move |_this, cx| {
            cx.background_spawn(async move {
                run_event_worker(sender);
            })
            .await;
        });

        let event_ui_task = cx.spawn(async move |this, cx| {
            loop {
                loop {
                    match receiver.try_recv() {
                        Ok(snapshot) => {
                            if this
                                .update(cx, |view, cx| {
                                    view.snapshot = snapshot;
                                    cx.notify();
                                })
                                .is_err()
                            {
                                return;
                            }
                        }
                        Err(TryRecvError::Empty) => break,
                        Err(TryRecvError::Disconnected) => return,
                    }
                }

                cx.background_executor().timer(EVENT_UI_POLL_INTERVAL).await;
            }
        });

        Self {
            page: Page::Home,
            light_theme,
            preference_notice: format!("Preference file: {}", theme_file().display()),
            snapshot: LiveSnapshot {
                status: "Connecting to Hyprland event stream…".to_owned(),
                ..LiveSnapshot::default()
            },
            _event_worker_task: event_worker_task,
            _event_ui_task: event_ui_task,
        }
    }

    fn nav_item(
        &self,
        page: Page,
        title: &'static str,
        icon: IconName,
        cx: &mut Context<Self>,
    ) -> SidebarMenuItem {
        SidebarMenuItem::new(title)
            .icon(icon)
            .active(self.page == page)
            .on_click(cx.listener(move |view, _, _, cx| {
                view.page = page;
                cx.notify();
            }))
    }

    fn render_sidebar(&self, cx: &mut Context<Self>) -> impl IntoElement {
        Sidebar::new("hyprdesk-sidebar")
            .collapsible(SidebarCollapsible::None)
            .w(px(248.))
            .header(
                SidebarHeader::new().child(
                    h_flex()
                        .items_center()
                        .gap_3()
                        .child(
                            div()
                                .size_10()
                                .rounded(px(13.))
                                .bg(cx.theme().primary)
                                .text_color(cx.theme().primary_foreground)
                                .items_center()
                                .justify_center()
                                .font_weight(FontWeight::BOLD)
                                .child("H"),
                        )
                        .child(
                            v_flex()
                                .gap_0()
                                .child(
                                    div()
                                        .font_weight(FontWeight::BOLD)
                                        .text_color(cx.theme().foreground)
                                        .child("HyprDesk"),
                                )
                                .child(
                                    div()
                                        .text_xs()
                                        .text_color(cx.theme().muted_foreground)
                                        .child("HYPRLAND CONTROL"),
                                ),
                        ),
                ),
            )
            .child(
                SidebarGroup::new("Workspace").child(SidebarMenu::new().children([
                    self.nav_item(Page::Home, "Home", IconName::LayoutDashboard, cx),
                    self.nav_item(Page::Windows, "Window Studio", IconName::Folder, cx),
                    self.nav_item(Page::Workspaces, "Workspaces", IconName::Calendar, cx),
                ])),
            )
            .child(
                SidebarGroup::new("Configuration").child(SidebarMenu::new().children([
                    self.nav_item(Page::Appearance, "Theme Studio", IconName::Settings, cx),
                    self.nav_item(Page::Keybinds, "Keybinds", IconName::Inbox, cx),
                    self.nav_item(Page::Settings, "Settings", IconName::Settings, cx),
                ])),
            )
            .footer(
                SidebarFooter::new().child(
                    v_flex()
                        .gap_1()
                        .child(
                            div()
                                .text_xs()
                                .font_weight(FontWeight::BOLD)
                                .text_color(cx.theme().muted_foreground)
                                .child("SESSION"),
                        )
                        .child(div().text_sm().text_color(cx.theme().foreground).child(
                            if self.snapshot.connected {
                                "Hyprland connected"
                            } else {
                                "Waiting for Hyprland"
                            },
                        ))
                        .child(
                            div()
                                .text_xs()
                                .text_color(cx.theme().muted_foreground)
                                .child("Noctalia remains your shell"),
                        ),
                ),
            )
    }

    fn set_theme(&mut self, light: bool, cx: &mut Context<Self>) {
        self.light_theme = light;
        Theme::change(
            if light {
                ThemeMode::Light
            } else {
                ThemeMode::Dark
            },
            None,
            cx,
        );
        cx.refresh_windows();
        self.preference_notice = match save_theme(light) {
            Ok(()) => format!("Saved {} appearance", if light { "light" } else { "dark" }),
            Err(error) => format!("Appearance changed; preference save failed: {error}"),
        };
        cx.notify();
    }

    fn refresh_now(&mut self, cx: &mut Context<Self>) {
        self.snapshot.status = "Refreshing Hyprland state…".to_owned();
        cx.notify();
        cx.spawn(async move |this, cx| {
            let snapshot = cx
                .background_spawn(async move { read_live_snapshot() })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.snapshot = snapshot;
                cx.notify();
            });
        })
        .detach();
    }

    fn render_home(&self, cx: &mut Context<Self>) -> impl IntoElement {
        let monitor_count = self
            .snapshot
            .monitors
            .map(|v| v.to_string())
            .unwrap_or_else(|| "—".to_owned());
        let workspace_count = self
            .snapshot
            .workspaces
            .map(|v| v.to_string())
            .unwrap_or_else(|| "—".to_owned());
        let window_count = self
            .snapshot
            .windows
            .map(|v| v.to_string())
            .unwrap_or_else(|| "—".to_owned());

        v_flex()
            .size_full()
            .gap_5()
            .p_6()
            .child(
                h_flex()
                    .items_center()
                    .justify_between()
                    .child(
                        v_flex()
                            .gap_1()
                            .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Desktop Overview"))
                            .child(div().text_sm().text_color(cx.theme().muted_foreground).child("A focused control room for your Hyprland session.")),
                    )
                    .child(
                        Button::new("refresh-status")
                            .ghost()
                            .label("Refresh status")
                            .on_click(cx.listener(|view, _, _, cx| view.refresh_now(cx))),
                    ),
            )
            .child(
                h_flex()
                    .items_center()
                    .justify_between()
                    .gap_4()
                    .p_5()
                    .rounded(px(20.))
                    .bg(cx.theme().popover)
                    .border_1()
                    .border_color(cx.theme().border)
                    .child(
                        v_flex()
                            .flex_1()
                            .gap_2()
                            .child(div().text_xs().font_weight(FontWeight::BOLD).text_color(cx.theme().primary).child("HYPRLAND WORKSPACE"))
                            .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Your desktop, in flow."))
                            .child(div().text_sm().text_color(cx.theme().muted_foreground).child("Manage the compositor from one consistent native interface. Noctalia stays in charge of your panel and dock."))
                            .child(div().text_xs().text_color(cx.theme().muted_foreground).child(self.snapshot.status.clone())),
                    )
                    .child(
                        v_flex()
                            .items_end()
                            .gap_2()
                            .child(
                                div()
                                    .rounded(px(999.))
                                    .bg(cx.theme().primary.opacity(0.12))
                                    .px_3()
                                    .py_2()
                                    .text_xs()
                                    .font_weight(FontWeight::BOLD)
                                    .text_color(cx.theme().primary)
                                    .child(if self.snapshot.connected { "HYPRLAND ONLINE" } else { "SESSION OFFLINE" }),
                            )
                            .child(div().text_xs().text_color(cx.theme().muted_foreground).child(self.snapshot.version.clone())),
                    ),
            )
            .child(
                h_flex()
                    .gap_3()
                    .child(metric_card("MONITORS", monitor_count, "Detected through Hyprland IPC", cx))
                    .child(metric_card("WORKSPACES", workspace_count, "Current compositor workspaces", cx))
                    .child(metric_card("WINDOWS", window_count, "Current compositor clients", cx)),
            )
            .child(div().text_lg().font_weight(FontWeight::SEMIBOLD).text_color(cx.theme().foreground).child("Control spaces"))
            .child(
                h_flex()
                    .gap_3()
                    .child(info_panel("Appearance", "Choose the application theme and keep it consistent across views.", cx))
                    .child(info_panel("Window management", "Window counts come from the live compositor. Editing rules is not enabled yet.", cx)),
            )
            .child(
                h_flex()
                    .gap_3()
                    .child(info_panel("Keyboard shortcuts", "The configuration core is retained; the visual keybind editor is not connected yet.", cx))
                    .child(info_panel("Input", "Keyboard and pointer options are part of the desktop companion; their controls are not connected yet.", cx))
                    .child(info_panel("System", "Optional service integrations are reported only when detected. No service state is simulated.", cx))
                    .child(info_panel("Safe configuration", "Backups, guarded writes and rollback logic remain in hyprdesk-core.", cx)),
            )
    }

    fn render_appearance(&self, cx: &mut Context<Self>) -> impl IntoElement {
        v_flex()
            .size_full()
            .gap_5()
            .p_6()
            .child(
                v_flex()
                    .gap_1()
                    .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Theme Studio"))
                    .child(div().text_sm().text_color(cx.theme().muted_foreground).child("Choose the appearance for the complete application.")),
            )
            .child(
                h_flex()
                    .gap_3()
                    .child(
                        v_flex()
                            .flex_1()
                            .gap_3()
                            .p_5()
                            .rounded(px(16.))
                            .bg(cx.theme().popover)
                            .border_1()
                            .border_color(cx.theme().border)
                            .child(div().text_lg().font_weight(FontWeight::SEMIBOLD).text_color(cx.theme().foreground).child("Dark appearance"))
                            .child(div().text_sm().text_color(cx.theme().muted_foreground).child("Deep surfaces with restrained accents and high-contrast text."))
                            .child(
                                Button::new("use-dark-theme")
                                    .primary()
                                    .label(if self.light_theme { "Use dark" } else { "Current theme" })
                                    .on_click(cx.listener(|view, _, _, cx| view.set_theme(false, cx))),
                            ),
                    )
                    .child(
                        v_flex()
                            .flex_1()
                            .gap_3()
                            .p_5()
                            .rounded(px(16.))
                            .bg(cx.theme().popover)
                            .border_1()
                            .border_color(cx.theme().border)
                            .child(div().text_lg().font_weight(FontWeight::SEMIBOLD).text_color(cx.theme().foreground).child("Light appearance"))
                            .child(div().text_sm().text_color(cx.theme().muted_foreground).child("Bright surfaces with clear separators and readable secondary text."))
                            .child(
                                Button::new("use-light-theme")
                                    .primary()
                                    .label(if self.light_theme { "Current theme" } else { "Use light" })
                                    .on_click(cx.listener(|view, _, _, cx| view.set_theme(true, cx))),
                            ),
                    ),
            )
            .child(info_panel("Preference storage", "The selected mode is stored in the HyprDesk user configuration directory.", cx))
            .child(div().text_xs().text_color(cx.theme().muted_foreground).child(self.preference_notice.clone()))
    }

    fn render_content(&self, cx: &mut Context<Self>) -> impl IntoElement {
        match self.page {
            Page::Home => self.render_home(cx).into_any_element(),
            Page::Appearance => self.render_appearance(cx).into_any_element(),
            Page::Windows => v_flex()
                .size_full()
                .gap_5()
                .p_6()
                .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Window Studio"))
                .child(info_panel("Read-only session overview", "The live client count is shown on Home. Window rules and per-application settings remain disabled until their editor is connected.", cx))
                .child(metric_card("CURRENT WINDOWS", self.snapshot.windows.map(|v| v.to_string()).unwrap_or_else(|| "—".to_owned()), "Real Hyprland client count", cx)).into_any_element(),
            Page::Keybinds => v_flex()
                .size_full()
                .gap_5()
                .p_6()
                .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Keybinds"))
                .child(info_panel("Editor not connected", "The configuration core is retained. The keybind editor will be enabled after parsing, conflict detection, preview and rollback are connected.", cx)).into_any_element(),
            Page::Workspaces => v_flex()
                .size_full()
                .gap_5()
                .p_6()
                .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Workspaces"))
                .child(h_flex().gap_3()
                    .child(metric_card("WORKSPACES", self.snapshot.workspaces.map(|v| v.to_string()).unwrap_or_else(|| "—".to_owned()), "Read from Hyprland IPC", cx))
                    .child(metric_card("MONITORS", self.snapshot.monitors.map(|v| v.to_string()).unwrap_or_else(|| "—".to_owned()), "Detected display outputs", cx)))
                .child(info_panel("Workspace editor", "Live counts are real compositor data. Workspace creation and layout editing are not enabled in this migration milestone.", cx)).into_any_element(),
            Page::Settings => v_flex()
                .size_full()
                .gap_5()
                .p_6()
                .child(div().text_2xl().font_weight(FontWeight::BOLD).text_color(cx.theme().foreground).child("Settings"))
                .child(info_panel("Application runtime", "HyprDesk uses GPUI Kit and its native GPU-rendered window runtime.", cx))
                .child(info_panel("Hyprland session", "Session state is refreshed in a background task. Missing sessions and failed values are shown as unavailable.", cx))
                .child(div().text_sm().text_color(cx.theme().muted_foreground).child(format!("Hyprland: {}", self.snapshot.version)))
                .child(div().text_sm().text_color(cx.theme().muted_foreground).child(format!("Theme preference: {}", theme_file().display()))).into_any_element(),
        }
    }
}

impl Render for HyprDesk {
    fn render(&mut self, _: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        v_flex()
            .size_full()
            .bg(cx.theme().background)
            .child(
                TitleBar::new().child(
                    h_flex()
                        .w_full()
                        .h(px(44.))
                        .px_4()
                        .items_center()
                        .justify_between()
                        .child(
                            h_flex()
                                .items_center()
                                .gap_2()
                                .child(div().size_2().rounded(px(99.)).bg(cx.theme().primary))
                                .child(
                                    div()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(cx.theme().foreground)
                                        .child("HyprDesk"),
                                ),
                        )
                        .child(
                            div()
                                .text_xs()
                                .text_color(cx.theme().muted_foreground)
                                .child("HYPRLAND DESKTOP COMPANION"),
                        ),
                ),
            )
            .child(
                h_flex().flex_1().child(self.render_sidebar(cx)).child(
                    v_flex()
                        .size_full()
                        .flex_1()
                        .min_w_0()
                        .child(
                            h_flex()
                                .h(px(56.))
                                .px_6()
                                .items_center()
                                .justify_between()
                                .border_1()
                                .border_color(cx.theme().border)
                                .child(
                                    div()
                                        .text_sm()
                                        .font_weight(FontWeight::SEMIBOLD)
                                        .text_color(cx.theme().foreground)
                                        .child(self.page.title()),
                                )
                                .child(
                                    Button::new("toggle-appearance")
                                        .ghost()
                                        .label(if self.light_theme {
                                            "Light mode"
                                        } else {
                                            "Dark mode"
                                        })
                                        .on_click(cx.listener(|view, _, _, cx| {
                                            let next = !view.light_theme;
                                            view.set_theme(next, cx);
                                        })),
                                ),
                        )
                        .child(
                            div()
                                .flex_1()
                                .overflow_y_scrollbar()
                                .child(self.render_content(cx)),
                        ),
                ),
            )
    }
}

fn main() {
    let light_theme = load_light_theme();
    gpui_kit::application()
        .with_assets(gpui_kit::assets::Assets)
        .run(move |cx| {
            gpui_kit::init(cx);
            Theme::change(
                if light_theme {
                    ThemeMode::Light
                } else {
                    ThemeMode::Dark
                },
                None,
                cx,
            );

            let window_options = WindowOptions {
                window_bounds: Some(WindowBounds::centered(None, size(px(1120.), px(760.)), cx)),
                ..TitleBar::window_options()
            };

            gpui_kit::open_window(window_options, cx, move |window, cx| {
                window.activate_window();
                window.set_window_title("HyprDesk");
                cx.new(move |cx| HyprDesk::new(cx, light_theme))
            })
            .detach_and_log_err(cx);
        });
}
