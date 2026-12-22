//! The Home overview and its sidebar, following
//! `docs/design/HOME_DESIGN_REFERENCE.md`.
//!
//! All values come from providers sampled on background threads. A source that
//! is missing is shown as unavailable; nothing is filled with sample data.

use std::{
    collections::VecDeque,
    f32::consts::{FRAC_PI_2, TAU},
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    time::Instant,
};

use gpui_kit::assets::IconName as Glyph;
use gpui_kit::component::{
    Icon,
    input::{Input, InputEvent, InputState},
    slider::{Slider, SliderEvent, SliderState},
    tooltip::Tooltip,
};
use gpui_kit::prelude::FluentBuilder as _;
use hyprdesk_core::overview::{
    LocalTime, NowPlaying, PowerAction, night_light_available, read_battery_health,
    read_cpu_frequency_ghz, read_firewall_service_active, read_local_time, read_now_playing,
    read_pending_updates, run_power_action, toggle_night_light,
};
use hyprdesk_core::{BluetoothSnapshot, DiskSnapshot, GpuSnapshot, WifiSnapshot, read_batteries};

use super::*;

gpui_kit::assets::icon_assets!(
    HomeIcons,
    [
        Activity,
        BellOff,
        Bluetooth,
        HardDrive,
        LayoutGrid,
        Lock,
        Mic,
        MicOff,
        Music,
        Package,
        PanelTop,
        Power,
        ShieldAlert,
        SkipBack,
        SkipForward,
        SlidersHorizontal,
        SunMoon,
        Thermometer,
        Volume2,
        VolumeX,
        Wifi
    ]
);

/// The component icon set plus the few extra glyphs Home needs.
pub(crate) struct AppAssets;

impl AssetSource for AppAssets {
    fn load(&self, path: &str) -> Result<Option<std::borrow::Cow<'static, [u8]>>> {
        match HomeIcons.load(path)? {
            Some(bytes) => Ok(Some(bytes)),
            None => gpui_kit::assets::Assets.load(path),
        }
    }

    fn list(&self, path: &str) -> Result<Vec<SharedString>> {
        let mut entries = gpui_kit::assets::Assets.list(path)?;
        entries.extend(HomeIcons.list(path)?);
        entries.sort();
        entries.dedup();
        Ok(entries)
    }
}

actions!(hyprdesk, [FocusSearch]);

const HISTORY_SAMPLES: usize = 60;
const SIDEBAR_WIDTH: f32 = 240.;

// ---------------------------------------------------------------- palette ----

#[derive(Clone, Copy)]
pub(crate) struct Palette {
    sidebar: Rgba,
    pub text: Rgba,
    nav: Rgba,
    secondary: Rgba,
    pub muted: Rgba,
    label: Rgba,
    pub teal: Rgba,
    pub teal_ink: Rgba,
    teal_soft: Rgba,
    indigo: Rgba,
    indigo_ink: Rgba,
    amber: Rgba,
    amber_text: Rgba,
    amber_soft: Rgba,
    hero_top: Rgba,
    hero_bottom: Rgba,
    panel: Rgba,
    card: Rgba,
    pub border: Rgba,
    control: Rgba,
    well: Rgba,
    pub popover: Rgba,
    workspace: Rgba,
    windows: [Rgba; 4],
}

pub(crate) fn palette(light: bool) -> Palette {
    if light {
        Palette {
            sidebar: rgb(0xffffff),
            text: rgb(0x101828),
            nav: rgb(0x344054),
            secondary: rgb(0x475467),
            muted: rgb(0x5d6678),
            label: rgb(0x667085),
            teal: rgb(0x0f766e),
            teal_ink: rgb(0xffffff),
            teal_soft: rgba(0x0f766e1f),
            indigo: rgb(0x4f46e5),
            indigo_ink: rgb(0xffffff),
            amber: rgb(0xd97706),
            amber_text: rgb(0x92400e),
            amber_soft: rgba(0xd977061f),
            hero_top: rgb(0xffffff),
            hero_bottom: rgb(0xfafbfe),
            panel: rgb(0xffffff),
            card: rgb(0xffffff),
            border: rgba(0x1018281a),
            control: rgba(0x1018280a),
            well: rgba(0x1018280d),
            popover: rgb(0xffffff),
            workspace: rgb(0xe9edf5),
            windows: [rgb(0xc7d2fe), rgb(0x99f6e4), rgb(0xcbd5e1), rgb(0xddd6fe)],
        }
    } else {
        Palette {
            sidebar: rgba(0xffffff07),
            text: rgb(0xeef2fa),
            nav: rgb(0xc6cfe0),
            secondary: rgb(0xb7c1d6),
            muted: rgb(0x9ba8c0),
            label: rgb(0x8391ad),
            teal: rgb(0x5eead4),
            teal_ink: rgb(0x07201d),
            teal_soft: rgba(0x5eead424),
            indigo: rgb(0xa5b4fc),
            indigo_ink: rgb(0x11163a),
            amber: rgb(0xfbbf24),
            amber_text: rgb(0xfcd34d),
            amber_soft: rgba(0xfbbf241a),
            hero_top: rgba(0xffffff11),
            hero_bottom: rgba(0xffffff06),
            panel: rgba(0xffffff0a),
            card: rgba(0xffffff09),
            border: rgba(0xffffff17),
            control: rgba(0xffffff0d),
            well: rgba(0x00000042),
            popover: rgb(0x151b29),
            workspace: rgb(0x111a2a),
            windows: [rgb(0x27365c), rgb(0x1f4a49), rgb(0x2a3352), rgb(0x3b2f52)],
        }
    }
}

// ------------------------------------------------------------------ state ----

#[derive(Default)]
enum Reading<T> {
    #[default]
    Loading,
    Ready(T),
    Unavailable(String),
}

impl<T> Reading<T> {
    fn ready(&self) -> Option<&T> {
        match self {
            Self::Ready(value) => Some(value),
            _ => None,
        }
    }

    fn from_result<E: std::fmt::Display>(result: Result<T, E>) -> Self {
        match result {
            Ok(value) => Self::Ready(value),
            Err(error) => Self::Unavailable(error.to_string()),
        }
    }
}

struct AudioState {
    percent: f32,
    muted: bool,
    device: Option<String>,
    microphone_muted: Option<bool>,
}

struct Network {
    down_per_second: f64,
    up_per_second: f64,
}

enum Update {
    Time(Option<LocalTime>),
    Pulse {
        temperature: Option<f32>,
        frequency: Option<f32>,
        network: Option<Network>,
        gpu: Option<GpuSnapshot>,
    },
    Audio(Reading<AudioState>),
    Brightness(Reading<u8>),
    Media(Option<NowPlaying>),
    Focus(Reading<bool>),
    Wifi(Reading<WifiSnapshot>),
    Bluetooth(Reading<BluetoothSnapshot>),
    Health {
        disk: Option<DiskSnapshot>,
        battery_health: Option<u8>,
        battery: Option<(u8, bool)>,
        firewall: Option<bool>,
    },
    Updates(Option<usize>),
}

#[derive(Default)]
struct Telemetry {
    time: Option<LocalTime>,
    temperature: Option<f32>,
    frequency: Option<f32>,
    threads: Option<usize>,
    network: Option<Network>,
    gpu: Option<GpuSnapshot>,
    network_history: VecDeque<f32>,
    gpu_history: VecDeque<f32>,
    audio: Reading<AudioState>,
    brightness: Reading<u8>,
    media: Option<NowPlaying>,
    focus: Reading<bool>,
    wifi: Reading<WifiSnapshot>,
    bluetooth: Reading<BluetoothSnapshot>,
    night_light: bool,
    disk: Option<DiskSnapshot>,
    battery_health: Option<u8>,
    battery: Option<(u8, bool)>,
    firewall: Option<bool>,
    /// `None` until the first check finishes; `Some(None)` when unsupported.
    updates: Option<Option<usize>>,
}

fn push_sample(history: &mut VecDeque<f32>, sample: f32) {
    if history.len() == HISTORY_SAMPLES {
        history.pop_front();
    }
    history.push_back(sample);
}

impl Telemetry {
    fn apply(&mut self, update: Update, writing_volume: bool, writing_brightness: bool) {
        match update {
            Update::Time(time) => self.time = time,
            Update::Pulse {
                temperature,
                frequency,
                network,
                gpu,
            } => {
                self.temperature = temperature;
                self.frequency = frequency;
                if let Some(network) = &network {
                    push_sample(&mut self.network_history, network.down_per_second as f32);
                }
                if let Some(busy) = gpu.as_ref().and_then(|gpu| gpu.busy_percent) {
                    push_sample(&mut self.gpu_history, busy as f32);
                }
                self.network = network;
                self.gpu = gpu;
            }
            // A sample taken before our own write must not move the slider back.
            Update::Audio(audio) if !writing_volume => self.audio = audio,
            Update::Brightness(value) if !writing_brightness => self.brightness = value,
            Update::Audio(_) | Update::Brightness(_) => {}
            Update::Media(media) => self.media = media,
            Update::Focus(focus) => self.focus = focus,
            Update::Wifi(wifi) => self.wifi = wifi,
            Update::Bluetooth(bluetooth) => self.bluetooth = bluetooth,
            Update::Health {
                disk,
                battery_health,
                battery,
                firewall,
            } => {
                self.disk = disk;
                self.battery_health = battery_health;
                self.battery = battery;
                self.firewall = firewall;
            }
            Update::Updates(count) => self.updates = Some(count),
        }
    }
}

#[derive(Default)]
struct Writer {
    pending: Option<f32>,
    in_flight: bool,
    dragging: bool,
}

impl Writer {
    fn busy(&self) -> bool {
        self.in_flight || self.dragging || self.pending.is_some()
    }
}

pub(crate) struct HomeState {
    data: Telemetry,
    volume_slider: Entity<SliderState>,
    brightness_slider: Entity<SliderState>,
    volume: Writer,
    brightness: Writer,
    pub search: Entity<InputState>,
    /// Sampling pauses while another page is shown.
    visible: Arc<AtomicBool>,
    notice: Option<String>,
    switching: Option<&'static str>,
    power_menu: bool,
    power_confirm: Option<PowerAction>,
    heading_font: Option<SharedString>,
    body_font: Option<SharedString>,
    _subscriptions: Vec<Subscription>,
    _updates: Task<()>,
}

fn sample<F>(visible: Arc<AtomicBool>, interval: Duration, sender: Sender<Update>, mut read: F)
where
    F: FnMut() -> Update + Send + 'static,
{
    // Dedicated threads: these loops must not occupy GPUI's background
    // executor. They stop when the window that owns the flag is gone.
    let visible = Arc::downgrade(&visible);
    thread::spawn(move || {
        loop {
            let Some(shown) = visible.upgrade().map(|flag| flag.load(Ordering::Relaxed)) else {
                return;
            };
            if !shown {
                thread::sleep(Duration::from_millis(400));
                continue;
            }
            if sender.send(read()).is_err() {
                return;
            }
            thread::sleep(interval);
        }
    });
}

fn read_audio_state() -> Reading<AudioState> {
    let device = read_audio_devices().ok().and_then(|devices| {
        devices
            .into_iter()
            .find(|device| device.is_default && !device.is_input)
            .map(|device| match device.name.split_once(" [") {
                Some((name, _)) => name.to_owned(),
                None => device.name,
            })
    });
    Reading::from_result(read_default_audio().map(|audio| AudioState {
        percent: audio.volume * 100.,
        muted: audio.muted,
        device,
        microphone_muted: read_default_audio_source().ok().map(|source| source.muted),
    }))
}

fn start_sampling(visible: &Arc<AtomicBool>) -> mpsc::Receiver<Update> {
    let (sender, receiver) = mpsc::channel();
    let spawn = |interval: u64, read: Box<dyn FnMut() -> Update + Send>| {
        sample(
            visible.clone(),
            Duration::from_millis(interval),
            sender.clone(),
            read,
        );
    };

    spawn(10_000, Box::new(|| Update::Time(read_local_time())));

    let mut previous: Option<(NetworkSnapshot, Instant)> = None;
    spawn(
        1_000,
        Box::new(move || {
            let current = read_network_snapshot()
                .ok()
                .map(|counters| (counters, Instant::now()));
            let network =
                previous
                    .as_ref()
                    .zip(current.as_ref())
                    .map(|((before, then), (now, at))| {
                        let seconds = at.duration_since(*then).as_secs_f64().max(0.001);
                        Network {
                            down_per_second: now
                                .received_bytes
                                .saturating_sub(before.received_bytes)
                                as f64
                                / seconds,
                            up_per_second: now
                                .transmitted_bytes
                                .saturating_sub(before.transmitted_bytes)
                                as f64
                                / seconds,
                        }
                    });
            previous = current;
            Update::Pulse {
                temperature: read_cpu_temperature_celsius(),
                frequency: read_cpu_frequency_ghz(),
                network,
                gpu: read_gpu_snapshots().into_iter().next(),
            }
        }),
    );

    spawn(3_000, Box::new(|| Update::Audio(read_audio_state())));
    spawn(
        3_000,
        Box::new(|| {
            Update::Brightness(Reading::from_result(
                read_backlight_brightness().map(|brightness| brightness.percent),
            ))
        }),
    );
    spawn(2_000, Box::new(|| Update::Media(read_now_playing())));
    spawn(
        4_000,
        Box::new(|| Update::Focus(Reading::from_result(read_noctalia_dnd()))),
    );
    spawn(
        15_000,
        Box::new(|| Update::Wifi(Reading::from_result(read_wifi_snapshot()))),
    );
    spawn(
        10_000,
        Box::new(|| Update::Bluetooth(Reading::from_result(read_bluetooth_snapshot()))),
    );
    spawn(
        30_000,
        Box::new(|| {
            let battery = read_batteries().ok().and_then(|batteries| {
                batteries.into_iter().find_map(|battery| {
                    let discharging = battery.status.as_deref() == Some("Discharging");
                    Some((battery.capacity_percent?, discharging))
                })
            });
            Update::Health {
                disk: read_disk_snapshot().ok(),
                battery_health: read_battery_health(),
                battery,
                firewall: read_firewall_service_active(),
            }
        }),
    );
    spawn(
        30 * 60 * 1_000,
        Box::new(|| Update::Updates(read_pending_updates())),
    );

    receiver
}

impl HomeState {
    pub(crate) fn new(window: &mut Window, cx: &mut Context<HyprDesk>) -> Self {
        let volume_slider = cx.new(|_| SliderState::new().min(0.).max(100.).step(1.));
        // A floor of 1% keeps the panel from being switched off by a drag.
        let brightness_slider = cx.new(|_| SliderState::new().min(1.).max(100.).step(1.));
        let search = cx.new(|cx| InputState::new(window, cx).placeholder("Search pages"));

        let subscriptions = vec![
            cx.subscribe(&volume_slider, |view, _, event: &SliderEvent, cx| {
                match event {
                    SliderEvent::Change(value) => {
                        view.home.volume.dragging = true;
                        view.home.volume.pending = Some(value.end());
                    }
                    SliderEvent::Release(value) => {
                        view.home.volume.dragging = false;
                        view.home.volume.pending = Some(value.end());
                    }
                }
                view.write_volume(cx);
            }),
            cx.subscribe(&brightness_slider, |view, _, event: &SliderEvent, cx| {
                match event {
                    SliderEvent::Change(value) => {
                        view.home.brightness.dragging = true;
                        view.home.brightness.pending = Some(value.end());
                    }
                    SliderEvent::Release(value) => {
                        view.home.brightness.dragging = false;
                        view.home.brightness.pending = Some(value.end());
                    }
                }
                view.write_brightness(cx);
            }),
            cx.subscribe(&search, |view, search, event: &InputEvent, cx| {
                if let InputEvent::PressEnter { .. } = event {
                    let query = search.read(cx).value().to_lowercase();
                    if !query.is_empty()
                        && let Some((page, _, _)) =
                            nav_entries().find(|(_, title, _)| matches_query(title, &query))
                    {
                        view.page = page;
                    }
                }
                cx.notify();
            }),
        ];

        let visible = Arc::new(AtomicBool::new(true));
        let receiver = start_sampling(&visible);
        let updates = cx.spawn(async move |this, cx| {
            loop {
                let batch: Vec<Update> = receiver.try_iter().collect();
                if !batch.is_empty() {
                    let applied = this.update(cx, |view, cx| {
                        let writing_volume = view.home.volume.busy();
                        let writing_brightness = view.home.brightness.busy();
                        for update in batch {
                            view.home
                                .data
                                .apply(update, writing_volume, writing_brightness);
                        }
                        cx.notify();
                    });
                    if applied.is_err() {
                        return;
                    }
                }
                cx.background_executor().timer(EVENT_UI_POLL_INTERVAL).await;
            }
        });

        let fonts = cx.text_system().all_font_names();
        let installed = |name: &'static str| {
            fonts
                .iter()
                .any(|font| font == name)
                .then(|| SharedString::from(name))
        };
        let body_font = installed("Inter");

        Self {
            data: Telemetry {
                threads: thread::available_parallelism()
                    .ok()
                    .map(|count| count.get()),
                night_light: night_light_available(),
                ..Telemetry::default()
            },
            volume_slider,
            brightness_slider,
            volume: Writer::default(),
            brightness: Writer::default(),
            search,
            visible,
            notice: None,
            switching: None,
            power_menu: false,
            power_confirm: None,
            heading_font: installed("Space Grotesk").or_else(|| body_font.clone()),
            body_font,
            _subscriptions: subscriptions,
            _updates: updates,
        }
    }
}

// ---------------------------------------------------------------- actions ----

impl HyprDesk {
    fn write_volume(&mut self, cx: &mut Context<Self>) {
        if self.home.volume.in_flight {
            return;
        }
        let Some(percent) = self.home.volume.pending.take() else {
            return;
        };
        self.home.volume.in_flight = true;
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(async move {
                    set_default_audio_volume((percent / 100.).clamp(0., 1.))
                })
                .await;
            let _ = this.update(cx, |view, cx| {
                view.home.volume.in_flight = false;
                match result {
                    Ok(audio) => {
                        if let Reading::Ready(state) = &mut view.home.data.audio {
                            state.percent = audio.volume * 100.;
                            state.muted = audio.muted;
                        }
                        view.home.notice = None;
                    }
                    Err(error) => view.home.notice = Some(error.to_string()),
                }
                // Send whatever the slider moved to while this write ran.
                view.write_volume(cx);
                cx.notify();
            });
        })
        .detach();
    }

    fn write_brightness(&mut self, cx: &mut Context<Self>) {
        if self.home.brightness.in_flight {
            return;
        }
        let Some(percent) = self.home.brightness.pending.take() else {
            return;
        };
        self.home.brightness.in_flight = true;
        cx.spawn(async move |this, cx| {
            let result = cx
                .background_spawn(
                    async move { set_backlight_brightness(percent.clamp(1., 100.) as u8) },
                )
                .await;
            let _ = this.update(cx, |view, cx| {
                view.home.brightness.in_flight = false;
                match result {
                    Ok(brightness) => {
                        view.home.data.brightness = Reading::Ready(brightness.percent);
                        view.home.notice = None;
                    }
                    Err(error) => view.home.notice = Some(error.to_string()),
                }
                view.write_brightness(cx);
                cx.notify();
            });
        })
        .detach();
    }

    /// Run one provider write off the UI thread and apply what it read back.
    fn home_action<F>(&mut self, name: &'static str, cx: &mut Context<Self>, work: F)
    where
        F: FnOnce() -> Result<Option<Update>, String> + Send + 'static,
    {
        if self.home.switching.is_some() {
            return;
        }
        self.home.switching = Some(name);
        self.home.notice = None;
        cx.notify();
        cx.spawn(async move |this, cx| {
            let result = cx.background_spawn(async move { work() }).await;
            let _ = this.update(cx, |view, cx| {
                view.home.switching = None;
                match result {
                    Ok(Some(update)) => view.home.data.apply(update, false, false),
                    Ok(None) => {}
                    Err(error) => view.home.notice = Some(error),
                }
                cx.notify();
            });
        })
        .detach();
    }

    fn toggle_mute(&mut self, cx: &mut Context<Self>) {
        let Some(muted) = self.home.data.audio.ready().map(|audio| audio.muted) else {
            return;
        };
        self.home_action("mute", cx, move || {
            set_default_audio_mute(!muted).map_err(|error| error.to_string())?;
            Ok(Some(Update::Audio(read_audio_state())))
        });
    }

    fn transport(&mut self, action: &'static str, cx: &mut Context<Self>) {
        self.home_action("media", cx, move || {
            media_transport(action).map_err(|error| error.to_string())?;
            // Players publish their new state asynchronously.
            thread::sleep(Duration::from_millis(250));
            Ok(Some(Update::Media(read_now_playing())))
        });
    }

    fn power(&mut self, action: PowerAction, cx: &mut Context<Self>) {
        let destructive = matches!(action, PowerAction::Reboot | PowerAction::PowerOff);
        if destructive && self.home.power_confirm != Some(action) {
            self.home.power_confirm = Some(action);
            cx.notify();
            return;
        }
        self.home.power_menu = false;
        self.home.power_confirm = None;
        self.home_action("power", cx, move || run_power_action(action).map(|()| None));
    }

    fn focus_workspace_from_home(&mut self, id: u32, cx: &mut Context<Self>) {
        self.home_action("workspace", cx, move || {
            switch_workspace(id)
                .map(|()| None)
                .map_err(|error| format!("Could not switch workspace: {error}"))
        });
    }
}

// ----------------------------------------------------------- small pieces ----

fn icon(glyph: Glyph, size: f32, color: Rgba) -> Icon {
    Icon::new(glyph).size(px(size)).text_color(color)
}

fn text(size: f32, color: Rgba, content: impl Into<SharedString>) -> Div {
    div()
        .text_size(px(size))
        .text_color(color)
        .child(content.into())
}

fn heading(font: &Option<SharedString>, size: f32, content: impl Into<SharedString>) -> Div {
    div()
        .when_some(font.clone(), |this, font| this.font_family(font))
        .text_size(px(size))
        .font_weight(FontWeight::SEMIBOLD)
        .child(content.into())
}

fn format_rate(bytes_per_second: f64) -> String {
    if bytes_per_second >= 1_000_000. {
        format!("{:.1} MB/s", bytes_per_second / 1_000_000.)
    } else {
        format!("{:.0} KB/s", bytes_per_second / 1_000.)
    }
}

fn format_uptime(seconds: u64) -> String {
    let (days, hours, minutes) = (seconds / 86_400, seconds / 3_600 % 24, seconds / 60 % 60);
    match (days, hours) {
        (0, 0) => format!("up {minutes} min"),
        (0, _) => format!("up {hours} h {minutes} min"),
        _ => format!("up {days} d {hours} h"),
    }
}

fn paint_dot(window: &mut Window, center: Point<Pixels>, diameter: Pixels, color: Rgba) {
    window.paint_quad(
        fill(Bounds::centered_at(center, size(diameter, diameter)), color)
            .corner_radii(diameter / 2.),
    );
}

fn paint_arc(
    window: &mut Window,
    center: Point<Pixels>,
    radius: f32,
    fraction: f32,
    color: Rgba,
    round_caps: bool,
) {
    const WIDTH: f32 = 15.;
    let at = |turn: f32| {
        let angle = turn * TAU - FRAC_PI_2;
        point(
            center.x + px(radius * angle.cos()),
            center.y + px(radius * angle.sin()),
        )
    };
    let end = fraction.clamp(0., 0.9995);
    let radii = point(px(radius), px(radius));
    let mut path = PathBuilder::stroke(px(WIDTH));
    path.move_to(at(0.));
    path.arc_to(radii, px(0.), false, true, at(end.min(0.5)));
    if end > 0.5 {
        path.arc_to(radii, px(0.), false, true, at(end));
    }
    if let Ok(path) = path.build() {
        window.paint_path(path, color);
    }
    if round_caps {
        paint_dot(window, at(0.), px(WIDTH), color);
        paint_dot(window, at(end), px(WIDTH), color);
    }
}

/// Three concentric gauges: processor, memory, disk.
fn gauges(values: [(Option<f32>, Rgba); 3]) -> impl IntoElement {
    canvas(
        |_, _, _| (),
        move |bounds, _, window, _| {
            let center = bounds.center();
            for ((value, color), radius) in values.into_iter().zip([98., 76., 54.]) {
                let track = Rgba { a: 0.14, ..color };
                paint_arc(window, center, radius, 1., track, false);
                if let Some(value) = value.filter(|value| *value > 0.) {
                    paint_arc(window, center, radius, value, color, true);
                }
            }
        },
    )
    .size(px(220.))
}

/// A filled history graph, newest sample at the right edge.
fn sparkline(samples: Vec<f32>, ceiling: f32, color: Rgba) -> impl IntoElement {
    canvas(
        |_, _, _| (),
        move |bounds, _, window, _| {
            if samples.len() < 2 {
                return;
            }
            let step = bounds.size.width / (HISTORY_SAMPLES - 1) as f32;
            let start = bounds.right() - step * (samples.len() - 1) as f32;
            let points: Vec<Point<Pixels>> = samples
                .iter()
                .enumerate()
                .map(|(index, value)| {
                    let level = (value / ceiling).clamp(0., 1.);
                    point(
                        start + step * index as f32,
                        bounds.bottom() - px(1.) - (bounds.size.height - px(3.)) * level,
                    )
                })
                .collect();
            let mut area = PathBuilder::fill();
            area.move_to(point(start, bounds.bottom()));
            for position in &points {
                area.line_to(*position);
            }
            area.line_to(point(bounds.right(), bounds.bottom()));
            area.close();
            if let Ok(area) = area.build() {
                window.paint_path(area, Rgba { a: 0.16, ..color });
            }
            let mut line = PathBuilder::stroke(px(2.));
            line.move_to(points[0]);
            for position in &points[1..] {
                line.line_to(*position);
            }
            if let Ok(line) = line.build() {
                window.paint_path(line, color);
            }
        },
    )
    .w_full()
    .h(px(46.))
}

fn tip(label: &'static str) -> impl Fn(&mut Window, &mut App) -> AnyView {
    move |window, cx| Tooltip::new(label).build(window, cx)
}

/// A focusable, clickable surface with a visible keyboard focus ring.
fn pressable(id: impl Into<ElementId>, p: Palette) -> Stateful<Div> {
    div()
        .id(id)
        .tab_index(0)
        .cursor_pointer()
        .border_2()
        .border_color(rgba(0x00000000))
        .focus_visible(move |style| style.border_color(p.teal))
        .hover(|style| style.opacity(0.88))
        .active(|style| style.opacity(0.72))
}

struct Tile {
    id: &'static str,
    glyph: Glyph,
    title: &'static str,
    detail: String,
    on: bool,
    enabled: bool,
    accent: (Rgba, Rgba),
}

fn tile(tile: Tile, p: Palette) -> Stateful<Div> {
    let (background, ink) = if tile.on {
        tile.accent
    } else {
        (p.control, p.text)
    };
    let detail_color = if tile.on { ink } else { p.muted };
    let base = if tile.enabled {
        pressable(tile.id, p)
    } else {
        div().id(tile.id).border_2().opacity(0.55)
    };
    base.flex()
        .flex_col()
        .justify_between()
        .flex_1()
        .min_w_0()
        .min_h(px(76.))
        .gap_2()
        .px(px(12.))
        .py(px(10.))
        .rounded(px(18.))
        .bg(background)
        .when(!tile.on, |this| this.border_color(p.border))
        .child(icon(tile.glyph, 20., ink))
        .child(
            v_flex()
                .child(text(13., ink, tile.title).font_weight(FontWeight::SEMIBOLD))
                .child(text(11.5, detail_color, tile.detail).truncate()),
        )
}

fn round_button(id: &'static str, glyph: Glyph, p: Palette) -> Stateful<Div> {
    pressable(id, p)
        .flex()
        .items_center()
        .justify_center()
        .size(px(44.))
        .flex_none()
        .rounded(px(22.))
        .bg(p.control)
        .child(icon(glyph, 18., p.text))
}

fn nav_entries() -> impl Iterator<Item = (Page, &'static str, Option<&'static str>)> {
    [
        (Page::Home, "Home", None),
        (Page::ControlCenter, "Control Center", None),
        (Page::Launcher, "App Launcher", None),
        (Page::Activity, "Activity", None),
        (Page::Network, "Network", Some("CONNECT")),
        (Page::Bluetooth, "Bluetooth", Some("CONNECT")),
        (Page::Sound, "Sound", Some("CONNECT")),
        (Page::InputDevices, "Input devices", Some("CONNECT")),
        (Page::Display, "Displays", Some("DESKTOP")),
        (Page::Appearance, "Appearance", Some("DESKTOP")),
        (Page::ThemeStudio, "Themes", Some("DESKTOP")),
        (Page::AnimationStudio, "Animations", Some("DESKTOP")),
        (Page::LayoutStudio, "Layouts", Some("DESKTOP")),
        (Page::Windows, "Windows", Some("DESKTOP")),
        (Page::WindowRules, "Window rules", Some("DESKTOP")),
        (Page::Workspaces, "Workspaces", Some("DESKTOP")),
        (Page::Keybinds, "Keybinds", Some("DESKTOP")),
        (Page::ConfigEditor, "Config editor", Some("SYSTEM")),
        (Page::Integration, "Integration", Some("SYSTEM")),
        (Page::Profiles, "Profiles", Some("SYSTEM")),
        (Page::BackupRestore, "Backup and restore", Some("SYSTEM")),
        (Page::Diagnostics, "Diagnostics", Some("SYSTEM")),
        (Page::Settings, "Settings", Some("SYSTEM")),
        (Page::About, "About", Some("SYSTEM")),
    ]
    .into_iter()
}

fn matches_query(title: &str, query: &str) -> bool {
    title.to_lowercase().contains(query)
}

// ---------------------------------------------------------------- sidebar ----

impl HyprDesk {
    pub(crate) fn render_navigation(&self, cx: &mut Context<Self>) -> Div {
        let p = palette(self.light_theme);
        let query = self.home.search.read(cx).value().to_lowercase();

        let bar = |left: f32, top: f32, width: f32, height: f32| {
            div()
                .absolute()
                .left(px(left))
                .top(px(top))
                .w(px(width))
                .h(px(height))
                .rounded(px(2.))
                .bg(p.teal_ink)
        };
        let logo = h_flex()
            .gap(px(12.))
            .px(px(6.))
            .items_center()
            .child(
                div()
                    .relative()
                    .size(px(36.))
                    .rounded(px(11.))
                    .bg(p.teal)
                    .child(bar(10., 9., 3.4, 18.))
                    .child(bar(22.6, 9., 3.4, 18.))
                    .child(bar(11., 16.3, 14., 3.4)),
            )
            .child(
                heading(&self.home.heading_font, 19., "HyprDesk")
                    .font_weight(FontWeight::BOLD)
                    .text_color(p.text),
            );

        let search = h_flex()
            .h(px(44.))
            .flex_none()
            .items_center()
            .px(px(4.))
            .gap_1()
            .rounded(px(12.))
            .border_1()
            .border_color(p.border)
            .bg(p.well)
            .child(
                div()
                    .flex_1()
                    .min_w_0()
                    .child(Input::new(&self.home.search).appearance(false)),
            )
            .child(
                text(11., p.muted, "Ctrl K")
                    .px(px(7.))
                    .py(px(2.))
                    .mr(px(6.))
                    .flex_none()
                    .rounded(px(6.))
                    .border_1()
                    .border_color(p.border),
            );

        let mut entries = v_flex().gap(px(2.));
        let mut group = None;
        for (page, title, section) in nav_entries() {
            if !query.is_empty() && !matches_query(title, &query) {
                continue;
            }
            if section != group {
                group = section;
                if let Some(section) = section {
                    entries = entries.child(
                        text(11., p.label, section)
                            .font_weight(FontWeight::SEMIBOLD)
                            .px(px(12.))
                            .pt(px(12.))
                            .pb(px(4.)),
                    );
                }
            }
            let active = self.page == page;
            let color = if active { p.teal } else { p.nav };
            let glyph = match page {
                Page::Home => Some(Glyph::LayoutDashboard),
                Page::ControlCenter => Some(Glyph::SlidersHorizontal),
                Page::Launcher => Some(Glyph::LayoutGrid),
                Page::Activity => Some(Glyph::Activity),
                _ => None,
            };
            entries = entries.child(
                pressable(("nav", page as usize), p)
                    .flex()
                    .items_center()
                    .gap(px(11.))
                    .h(px(if glyph.is_some() { 36. } else { 31. }))
                    .px(px(10.))
                    .rounded(px(10.))
                    .when(active, |this| this.bg(p.teal_soft))
                    .when_some(glyph, |this, glyph| this.child(icon(glyph, 16., color)))
                    .child(
                        text(13.5, color, title)
                            .when(active, |this| this.font_weight(FontWeight::SEMIBOLD)),
                    )
                    .on_click(cx.listener(move |view, _, _, cx| {
                        view.page = page;
                        cx.notify();
                    })),
            );
        }

        v_flex()
            .w(px(SIDEBAR_WIDTH))
            .flex_none()
            .h_full()
            .px(px(16.))
            .py(px(22.))
            .gap(px(14.))
            .bg(p.sidebar)
            .border_r_1()
            .border_color(p.border)
            .when_some(self.home.body_font.clone(), |this, font| {
                this.font_family(font)
            })
            .child(logo)
            .child(search)
            .child(
                div()
                    .flex_1()
                    .min_h_0()
                    .overflow_y_scrollbar()
                    .child(entries),
            )
            .child(
                h_flex()
                    .flex_none()
                    .items_center()
                    .gap(px(10.))
                    .px(px(12.))
                    .py(px(10.))
                    .rounded(px(12.))
                    .bg(p.control)
                    .child(
                        div()
                            .size(px(8.))
                            .rounded_full()
                            .bg(if self.snapshot.connected {
                                p.teal
                            } else {
                                p.amber
                            }),
                    )
                    .child(text(
                        12.,
                        p.nav,
                        if self.snapshot.connected {
                            "Hyprland connected"
                        } else {
                            "Waiting for Hyprland"
                        },
                    )),
            )
    }
}

// ------------------------------------------------------------------- home ----

struct Attention {
    glyph: Glyph,
    title: String,
    detail: String,
}

impl HyprDesk {
    fn attention_items(&self) -> Vec<Attention> {
        let data = &self.home.data;
        let mut items = Vec::new();
        let mut add = |glyph, title: String, detail: &str| {
            items.push(Attention {
                glyph,
                title,
                detail: detail.to_owned(),
            })
        };
        if !self.snapshot.connected {
            add(
                Glyph::TriangleAlert,
                "Hyprland is not connected".to_owned(),
                "Windows and workspaces are unavailable",
            );
        }
        if let Some(count) = data.updates.flatten().filter(|count| *count > 0) {
            add(
                Glyph::Package,
                format!("{count} package updates"),
                "Install with your package manager",
            );
        }
        if data.firewall == Some(false) {
            add(
                Glyph::ShieldAlert,
                "No firewall service running".to_owned(),
                "Checked ufw, firewalld and nftables",
            );
        }
        if let Some((percent, true)) = data.battery
            && percent <= 20
        {
            add(
                Glyph::BatteryWarning,
                format!("Battery at {percent}%"),
                "Connect the charger",
            );
        }
        if let Some(health) = data.battery_health.filter(|health| *health < 80) {
            add(
                Glyph::BatteryWarning,
                format!("Battery health {health}%"),
                "Full capacity compared with its design",
            );
        }
        if let Some(disk) = data.disk.as_ref().filter(|disk| disk.used_percent >= 90) {
            add(
                Glyph::HardDrive,
                format!("Root disk {}% full", disk.used_percent),
                "Free some space on /",
            );
        }
        if let Some(temperature) = data.temperature.filter(|value| *value >= 90.) {
            add(
                Glyph::Thermometer,
                format!("Processor at {temperature:.0}°"),
                "See what is busy in Activity",
            );
        }
        items
    }

    fn greeting_header(&self, attention: usize, p: Palette, cx: &mut Context<Self>) -> Div {
        let data = &self.home.data;
        let greeting = match data.time.as_ref().map(|time| time.hour) {
            Some(5..=11) => "Good morning",
            Some(12..=17) => "Good afternoon",
            Some(_) => "Good evening",
            None => "Welcome",
        };
        let mut subtitle: Vec<String> = data
            .time
            .iter()
            .map(|time| time.date_label.clone())
            .collect();
        if let Some(seconds) = self.system_snapshot.uptime_seconds {
            subtitle.push(format_uptime(seconds));
        }

        h_flex()
            .flex_wrap()
            .items_center()
            .justify_between()
            .gap(px(14.))
            .min_h(px(58.))
            .child(
                v_flex()
                    .gap(px(3.))
                    .child(
                        heading(&self.home.heading_font, 30., greeting)
                            .line_height(px(36.))
                            .text_color(p.text),
                    )
                    .child(text(13., p.muted, subtitle.join(" · "))),
            )
            .child(
                h_flex()
                    .items_center()
                    .gap(px(10.))
                    .when(attention > 0, |this| {
                        this.child(
                            h_flex()
                                .h(px(44.))
                                .items_center()
                                .gap(px(9.))
                                .px(px(16.))
                                .rounded(px(22.))
                                .border_1()
                                .border_color(Rgba { a: 0.35, ..p.amber })
                                .bg(p.amber_soft)
                                .child(div().size(px(8.)).rounded_full().bg(p.amber))
                                .child(
                                    text(
                                        13.,
                                        p.amber_text,
                                        if attention == 1 {
                                            "1 item needs attention".to_owned()
                                        } else {
                                            format!("{attention} items need attention")
                                        },
                                    )
                                    .font_weight(FontWeight::SEMIBOLD),
                                ),
                        )
                    })
                    .child(
                        round_button("home-control-window", Glyph::PanelTop, p)
                            .tooltip(tip("Open Control Center window"))
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.open_page_window(
                                    Page::ControlCenter,
                                    "HyprDesk Control Center".to_owned(),
                                    cx,
                                )
                            })),
                    )
                    .child(
                        round_button("home-launcher-window", Glyph::LayoutGrid, p)
                            .tooltip(tip("Open App Launcher window"))
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.open_page_window(
                                    Page::Launcher,
                                    "HyprDesk App Launcher".to_owned(),
                                    cx,
                                )
                            })),
                    )
                    .child(round_button("home-theme", Glyph::SunMoon, p).on_click(
                        cx.listener(|view, _, _, cx| view.set_theme(!view.light_theme, cx)),
                    ))
                    .child(
                        round_button("home-power", Glyph::Power, p)
                            .tooltip(tip("Power"))
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.home.power_menu = !view.home.power_menu;
                                view.home.power_confirm = None;
                                cx.notify();
                            })),
                    ),
            )
    }

    fn power_menu(&self, p: Palette, cx: &mut Context<Self>) -> Div {
        let actions = [
            (PowerAction::Lock, "Lock"),
            (PowerAction::Suspend, "Suspend"),
            (PowerAction::Reboot, "Restart"),
            (PowerAction::PowerOff, "Shut down"),
        ];
        h_flex()
            .justify_end()
            .flex_wrap()
            .gap(px(8.))
            .children(actions.into_iter().map(|(action, label)| {
                let confirming = self.home.power_confirm == Some(action);
                pressable(("power", action as usize), p)
                    .px(px(14.))
                    .py(px(8.))
                    .rounded(px(12.))
                    .bg(if confirming { p.amber_soft } else { p.control })
                    .child(text(
                        13.,
                        if confirming { p.amber_text } else { p.text },
                        if confirming {
                            format!("Click again to {}", label.to_lowercase())
                        } else {
                            label.to_owned()
                        },
                    ))
                    .on_click(cx.listener(move |view, _, _, cx| view.power(action, cx)))
            }))
    }

    fn system_pulse(&self, p: Palette, stacked: bool, cx: &mut Context<Self>) -> Div {
        let data = &self.home.data;
        let system = &self.system_snapshot;
        let font = &self.home.heading_font;

        let processor_detail = match (data.threads, data.frequency) {
            (Some(threads), Some(ghz)) => format!("{threads} threads · {ghz:.1} GHz"),
            (Some(threads), None) => format!("{threads} threads"),
            _ => "Processor load".to_owned(),
        };
        let memory_detail = format!("{} of {}", system.memory_used, system.memory_total);
        let disk_detail = data.disk.as_ref().map_or_else(
            || "Root filesystem unavailable".to_owned(),
            |disk| {
                format!(
                    "{:.0} of {:.0} GB on /",
                    disk.used_bytes as f64 / 1e9,
                    disk.total_bytes as f64 / 1e9
                )
            },
        );
        let disk_fraction = data
            .disk
            .as_ref()
            .map(|disk| f32::from(disk.used_percent) / 100.);

        let legend = |title: &'static str, detail: String, value: Option<f32>, color: Rgba| {
            h_flex()
                .items_center()
                .justify_between()
                .gap(px(12.))
                .child(
                    h_flex()
                        .min_w_0()
                        .items_center()
                        .gap(px(12.))
                        .child(div().size(px(10.)).flex_none().rounded(px(3.)).bg(color))
                        .child(
                            v_flex()
                                .min_w_0()
                                .gap(px(2.))
                                .child(text(14., p.text, title).font_weight(FontWeight::SEMIBOLD))
                                .child(text(12., p.muted, detail).truncate()),
                        ),
                )
                .child(
                    heading(
                        font,
                        24.,
                        value.map_or_else(|| "—".to_owned(), |v| format!("{:.0}%", v * 100.)),
                    )
                    .flex_none()
                    .text_color(p.text),
                )
        };

        let dial = div()
            .relative()
            .size(px(220.))
            .flex_none()
            .child(gauges([
                (system.cpu_fraction, p.teal),
                (system.memory_fraction, p.indigo),
                (disk_fraction, p.amber),
            ]))
            .child(
                v_flex()
                    .absolute()
                    .top_0()
                    .left_0()
                    .size_full()
                    .items_center()
                    .justify_center()
                    .child(
                        heading(
                            font,
                            26.,
                            data.temperature
                                .map_or_else(|| "—".to_owned(), |value| format!("{value:.0}°")),
                        )
                        .font_weight(FontWeight::BOLD)
                        .text_color(p.text),
                    )
                    .child(text(
                        11.,
                        p.muted,
                        if data.temperature.is_some() {
                            "CPU temp"
                        } else {
                            "No sensor"
                        },
                    )),
            );

        let legends = v_flex()
            .flex_1()
            .min_w_0()
            .gap(px(18.))
            .child(legend(
                "Processor",
                processor_detail,
                system.cpu_fraction,
                p.teal,
            ))
            .child(legend(
                "Memory",
                memory_detail,
                system.memory_fraction,
                p.indigo,
            ))
            .child(legend("Disk", disk_detail, disk_fraction, p.amber));

        let graph = |title: &'static str, value: String, samples: Vec<f32>, ceiling, color| {
            v_flex()
                .flex_1()
                .min_w_0()
                .gap(px(8.))
                .px(px(14.))
                .py(px(12.))
                .rounded(px(16.))
                .bg(p.well)
                .child(
                    h_flex()
                        .justify_between()
                        .gap_2()
                        .child(text(12., p.muted, title).flex_none())
                        .child(text(12., p.text, value).truncate()),
                )
                .child(sparkline(samples, ceiling, color))
        };
        let network_value = data.network.as_ref().map_or_else(
            || "Measuring…".to_owned(),
            |network| {
                format!(
                    "Down {} · Up {}",
                    format_rate(network.down_per_second),
                    format_rate(network.up_per_second)
                )
            },
        );
        let network_ceiling = data
            .network_history
            .iter()
            .copied()
            .fold(100_000., f32::max);
        let gpu_value = data.gpu.as_ref().map_or_else(
            || "No GPU telemetry".to_owned(),
            |gpu| {
                let mut parts = Vec::new();
                if let Some(busy) = gpu.busy_percent {
                    parts.push(format!("{busy}%"));
                }
                if let Some(used) = gpu.vram_used_bytes {
                    parts.push(format!("{:.1} GiB VRAM", used as f64 / 1_073_741_824.));
                }
                if let Some((_, temperature)) = gpu.temperatures_millidegrees.first() {
                    parts.push(format!("{}°", temperature / 1000));
                }
                parts.join(" · ")
            },
        );

        v_flex()
            .flex_1()
            .min_w_0()
            .gap(px(16.))
            .px(px(24.))
            .py(px(22.))
            .rounded(px(24.))
            .border_1()
            .border_color(p.border)
            .bg(linear_gradient(
                160.,
                linear_color_stop(p.hero_top, 0.),
                linear_color_stop(p.hero_bottom, 1.),
            ))
            .child(
                h_flex()
                    .justify_between()
                    .items_center()
                    .child(heading(font, 18., "System pulse").text_color(p.text))
                    .child(
                        pressable("home-open-activity", p)
                            .px(px(6.))
                            .rounded(px(8.))
                            .child(text(13., p.teal, "Open Activity"))
                            .on_click(cx.listener(|view, _, _, cx| {
                                view.page = Page::Activity;
                                cx.notify();
                            })),
                    ),
            )
            .child(
                div()
                    .flex()
                    .items_center()
                    .gap(px(28.))
                    .when(stacked, |this| this.flex_col().items_stretch())
                    .child(h_flex().justify_center().child(dial))
                    .child(legends),
            )
            .child(div().flex_1())
            .child(
                h_flex()
                    .gap(px(14.))
                    .when(stacked, |this| this.flex_col().items_stretch())
                    .child(graph(
                        "Network",
                        network_value,
                        data.network_history.iter().copied().collect(),
                        network_ceiling,
                        p.teal,
                    ))
                    .child(graph(
                        "Graphics",
                        gpu_value,
                        data.gpu_history.iter().copied().collect(),
                        100.,
                        p.indigo,
                    )),
            )
    }

    fn quick_controls(&self, p: Palette, cx: &mut Context<Self>) -> Div {
        let data = &self.home.data;
        let busy = self.home.switching;
        let pending = |id: &str, detail: String| {
            if busy == Some(id) {
                "Applying…".to_owned()
            } else {
                detail
            }
        };

        let (wifi_on, wifi_enabled, wifi_detail) = match &data.wifi {
            Reading::Loading => (false, false, "Checking…".to_owned()),
            Reading::Unavailable(reason) => (false, false, reason.clone()),
            Reading::Ready(wifi) => (
                wifi.radio_enabled,
                true,
                if !wifi.radio_enabled {
                    "Off".to_owned()
                } else {
                    wifi.networks
                        .iter()
                        .find(|network| network.in_use)
                        .map_or_else(|| "Not connected".to_owned(), |n| n.ssid.clone())
                },
            ),
        };
        let (bt_on, bt_enabled, bt_detail) = match &data.bluetooth {
            Reading::Loading => (false, false, "Checking…".to_owned()),
            Reading::Unavailable(reason) => (false, false, reason.clone()),
            Reading::Ready(bluetooth) => match bluetooth.powered {
                None => (false, false, "No adapter".to_owned()),
                Some(false) => (false, true, "Off".to_owned()),
                Some(true) => {
                    let connected: Vec<&str> = bluetooth
                        .paired_devices
                        .iter()
                        .filter_map(|device| device.strip_suffix(" · Connected"))
                        .collect();
                    let detail = match connected.as_slice() {
                        [only] => only
                            .split_once(' ')
                            .map_or(*only, |(_, name)| name)
                            .to_owned(),
                        _ => format!("{} connected", connected.len()),
                    };
                    (true, true, detail)
                }
            },
        };
        let (focus_on, focus_enabled, focus_detail) = match &data.focus {
            Reading::Loading => (false, false, "Checking…".to_owned()),
            Reading::Unavailable(reason) => (false, false, reason.clone()),
            Reading::Ready(on) => (
                *on,
                true,
                if *on { "Do not disturb" } else { "Off" }.to_owned(),
            ),
        };

        let wifi = tile(
            Tile {
                id: "home-wifi",
                glyph: Glyph::Wifi,
                title: "Wi-Fi",
                detail: pending("wifi", wifi_detail),
                on: wifi_on,
                enabled: wifi_enabled,
                accent: (p.teal, p.teal_ink),
            },
            p,
        )
        .when(wifi_enabled, |this| {
            this.on_click(cx.listener(move |view, _, _, cx| {
                view.home_action("wifi", cx, move || {
                    set_wifi_radio(!wifi_on)
                        .map(|snapshot| Some(Update::Wifi(Reading::Ready(snapshot))))
                        .map_err(|error| error.to_string())
                });
            }))
        });
        let bluetooth = tile(
            Tile {
                id: "home-bluetooth",
                glyph: Glyph::Bluetooth,
                title: "Bluetooth",
                detail: pending("bluetooth", bt_detail),
                on: bt_on,
                enabled: bt_enabled,
                accent: (p.indigo, p.indigo_ink),
            },
            p,
        )
        .when(bt_enabled, |this| {
            this.on_click(cx.listener(move |view, _, _, cx| {
                view.home_action("bluetooth", cx, move || {
                    set_bluetooth_power(!bt_on)
                        .map(|snapshot| Some(Update::Bluetooth(Reading::Ready(snapshot))))
                        .map_err(|error| error.to_string())
                });
            }))
        });
        let focus = tile(
            Tile {
                id: "home-focus",
                glyph: Glyph::BellOff,
                title: "Focus",
                detail: pending("focus", focus_detail),
                on: focus_on,
                enabled: focus_enabled,
                accent: (p.indigo, p.indigo_ink),
            },
            p,
        )
        .when(focus_enabled, |this| {
            this.on_click(cx.listener(move |view, _, _, cx| {
                view.home_action("focus", cx, move || {
                    set_noctalia_dnd(!focus_on)
                        .map(|state| Some(Update::Focus(Reading::Ready(state))))
                        .map_err(|error| error.to_string())
                });
            }))
        });
        let night_available = data.night_light;
        let night = tile(
            Tile {
                id: "home-night",
                glyph: Glyph::Moon,
                title: "Night light",
                detail: pending(
                    "night",
                    if night_available {
                        "Toggle · state unknown".to_owned()
                    } else {
                        "Needs Noctalia".to_owned()
                    },
                ),
                on: false,
                enabled: night_available,
                accent: (p.teal, p.teal_ink),
            },
            p,
        )
        .when(night_available, |this| {
            this.on_click(cx.listener(|view, _, _, cx| {
                view.home_action("night", cx, || toggle_night_light().map(|()| None));
            }))
        });

        let slider_well = |title: &'static str,
                           value: String,
                           leading: Vec<Stateful<Div>>,
                           control: AnyElement| {
            v_flex()
                .gap(px(6.))
                .px(px(14.))
                .py(px(12.))
                .rounded(px(18.))
                .bg(p.well)
                .child(
                    h_flex()
                        .justify_between()
                        .items_center()
                        .gap_2()
                        .child(
                            h_flex()
                                .flex_none()
                                .items_center()
                                .gap_2()
                                .children(leading)
                                .child(text(13., p.text, title).font_weight(FontWeight::SEMIBOLD)),
                        )
                        .child(text(12.5, p.muted, value).min_w_0().truncate()),
                )
                .child(div().h(px(24.)).flex().items_center().child(control))
        };

        let (volume_label, volume_ready, muted) = match &data.audio {
            Reading::Loading => ("Checking…".to_owned(), false, false),
            Reading::Unavailable(reason) => (reason.clone(), false, false),
            Reading::Ready(audio) => (
                format!(
                    "{}{:.0}%{}",
                    audio
                        .device
                        .as_ref()
                        .map(|name| format!("{name} · "))
                        .unwrap_or_default(),
                    audio.percent,
                    if audio.muted { " · muted" } else { "" }
                ),
                true,
                audio.muted,
            ),
        };
        let mute = pressable("home-mute", p)
            .rounded(px(6.))
            .child(icon(
                if muted {
                    Glyph::VolumeX
                } else {
                    Glyph::Volume2
                },
                15.,
                p.text,
            ))
            .when(volume_ready, |this| {
                this.on_click(cx.listener(|view, _, _, cx| view.toggle_mute(cx)))
            });
        let microphone_muted = data.audio.ready().and_then(|audio| audio.microphone_muted);
        let microphone = microphone_muted.map(|muted| {
            pressable("home-microphone", p)
                .rounded(px(6.))
                .child(icon(
                    if muted { Glyph::MicOff } else { Glyph::Mic },
                    15.,
                    if muted { p.amber_text } else { p.text },
                ))
                .tooltip(tip(if muted {
                    "Unmute microphone"
                } else {
                    "Mute microphone"
                }))
                .on_click(cx.listener(move |view, _, _, cx| {
                    view.home_action("microphone", cx, move || {
                        set_default_audio_source_mute(!muted).map_err(|error| error.to_string())?;
                        Ok(Some(Update::Audio(read_audio_state())))
                    });
                }))
        });
        let (brightness_label, brightness_ready) = match &data.brightness {
            Reading::Loading => ("Checking…".to_owned(), false),
            Reading::Unavailable(reason) => (reason.clone(), false),
            Reading::Ready(percent) => (format!("Built-in · {percent}%"), true),
        };

        let (track, artist, playing) = data.media.as_ref().map_or_else(
            || {
                (
                    "Nothing playing".to_owned(),
                    "No media player".to_owned(),
                    false,
                )
            },
            |media| {
                (
                    media.title.clone(),
                    if media.artist.is_empty() {
                        "Now playing".to_owned()
                    } else {
                        media.artist.clone()
                    },
                    media.playing,
                )
            },
        );
        let has_media = data.media.is_some();
        let skip = |id: &'static str, glyph, action: &'static str, cx: &mut Context<Self>| {
            pressable(id, p)
                .p(px(4.))
                .rounded(px(10.))
                .child(icon(glyph, 16., p.text))
                .on_click(cx.listener(move |view, _, _, cx| view.transport(action, cx)))
        };
        let now_playing = h_flex()
            .items_center()
            .gap(px(12.))
            .px(px(14.))
            .py(px(12.))
            .rounded(px(18.))
            .bg(p.control)
            .child(
                div()
                    .size(px(46.))
                    .flex_none()
                    .flex()
                    .items_center()
                    .justify_center()
                    .rounded(px(12.))
                    .bg(p.windows[2])
                    .child(icon(Glyph::Music, 20., p.indigo)),
            )
            .child(
                v_flex()
                    .flex_1()
                    .min_w_0()
                    .gap(px(2.))
                    .child(
                        text(13., p.text, track)
                            .font_weight(FontWeight::SEMIBOLD)
                            .truncate(),
                    )
                    .child(text(12., p.muted, artist).truncate()),
            )
            .when(has_media, |this| {
                this.child(skip("home-previous", Glyph::SkipBack, "previous", cx))
                    .child(
                        pressable("home-play", p)
                            .size(px(44.))
                            .flex_none()
                            .flex()
                            .items_center()
                            .justify_center()
                            .rounded(px(22.))
                            .bg(p.text)
                            .child(icon(
                                if playing { Glyph::Pause } else { Glyph::Play },
                                16.,
                                p.popover,
                            ))
                            .on_click(
                                cx.listener(|view, _, _, cx| view.transport("play-pause", cx)),
                            ),
                    )
                    .child(skip("home-next", Glyph::SkipForward, "next", cx))
            });

        v_flex()
            .gap(px(12.))
            .p(px(16.))
            .rounded(px(24.))
            .border_1()
            .border_color(p.border)
            .bg(p.panel)
            .child(h_flex().gap(px(12.)).child(wifi).child(bluetooth))
            .child(h_flex().gap(px(12.)).child(focus).child(night))
            .child(slider_well(
                "Volume",
                volume_label,
                std::iter::once(mute).chain(microphone).collect(),
                Slider::new(&self.home.volume_slider)
                    .disabled(!volume_ready)
                    .accessibility_label("Volume")
                    .into_any_element(),
            ))
            .child(slider_well(
                "Brightness",
                brightness_label,
                Vec::new(),
                Slider::new(&self.home.brightness_slider)
                    .disabled(!brightness_ready)
                    .accessibility_label("Brightness")
                    .into_any_element(),
            ))
            .child(now_playing)
    }

    fn workspace_preview(&self, id: u32, p: Palette) -> Div {
        let monitor = self
            .snapshot
            .workspaces_inventory
            .iter()
            .find(|workspace| workspace.id == id)
            .and_then(|workspace| {
                self.snapshot
                    .monitor_areas
                    .iter()
                    .find(|area| area.name == workspace.monitor)
            });
        let mut preview = div()
            .relative()
            .flex_1()
            .min_h(px(84.))
            .w_full()
            .overflow_hidden();
        let Some(monitor) = monitor else {
            return preview;
        };
        let clients = self
            .snapshot
            .client_areas
            .iter()
            .filter(|client| client.workspace == i64::from(id));
        for (index, client) in clients.enumerate() {
            let left = ((client.x - monitor.x) / monitor.width).clamp(0., 1.);
            let top = ((client.y - monitor.y) / monitor.height).clamp(0., 1.);
            preview = preview.child(
                div()
                    .absolute()
                    .left(relative(left))
                    .top(relative(top))
                    .w(relative(
                        (client.width / monitor.width).clamp(0.04, 1. - left),
                    ))
                    .h(relative(
                        (client.height / monitor.height).clamp(0.04, 1. - top),
                    ))
                    .p(px(1.5))
                    .child(
                        div()
                            .size_full()
                            .overflow_hidden()
                            .rounded(px(5.))
                            .bg(p.windows[index % p.windows.len()])
                            .px(px(5.))
                            .py(px(2.))
                            .child(text(10., p.secondary, client.class.clone()).truncate()),
                    ),
            );
        }
        preview
    }

    fn workspace_tiles(&self, p: Palette, per_row: usize, cx: &mut Context<Self>) -> Div {
        let mut workspaces = self.snapshot.workspaces_inventory.clone();
        workspaces.sort_by_key(|workspace| workspace.id);
        let windows = match self.snapshot.windows {
            Some(1) => "1 window open".to_owned(),
            Some(count) => format!("{count} windows open"),
            None => "Window count unavailable".to_owned(),
        };

        let mut grid = v_flex().flex_1().gap(px(12.));
        for row in workspaces.chunks(per_row) {
            let mut line = h_flex().flex_1().items_stretch().gap(px(12.));
            for workspace in row {
                let id = workspace.id;
                let active = self.snapshot.active_workspace == Some(i64::from(id));
                line = line.child(
                    pressable(("home-workspace", id as usize), p)
                        .flex()
                        .flex_col()
                        .flex_1()
                        .min_w_0()
                        .min_h(px(130.))
                        .gap(px(8.))
                        .p(px(9.))
                        .rounded(px(16.))
                        .bg(p.workspace)
                        .border_color(if active { p.teal } else { p.border })
                        .child(self.workspace_preview(id, p))
                        .child(
                            h_flex()
                                .justify_between()
                                .gap_1()
                                .child(
                                    text(
                                        12.,
                                        p.text,
                                        if workspace.name == id.to_string() {
                                            format!("Workspace {id}")
                                        } else {
                                            format!("{id} · {}", workspace.name)
                                        },
                                    )
                                    .min_w_0()
                                    .truncate(),
                                )
                                .child(text(11., p.muted, workspace.windows.to_string())),
                        )
                        .on_click(cx.listener(move |view, _, _, cx| {
                            view.focus_workspace_from_home(id, cx)
                        })),
                );
            }
            // Keep tiles the same width on a short last row.
            for _ in row.len()..per_row {
                line = line.child(div().flex_1().min_w_0());
            }
            grid = grid.child(line);
        }
        if workspaces.is_empty() {
            grid = grid.child(text(
                13.,
                p.muted,
                if self.snapshot.connected {
                    "Hyprland reports no workspaces."
                } else {
                    "Workspaces appear when HyprDesk runs inside Hyprland."
                },
            ));
        }

        v_flex()
            .flex_1()
            .min_w_0()
            .gap(px(12.))
            .px(px(20.))
            .py(px(18.))
            .rounded(px(24.))
            .border_1()
            .border_color(p.border)
            .bg(p.card)
            .child(
                h_flex()
                    .justify_between()
                    .items_center()
                    .child(heading(&self.home.heading_font, 18., "Workspaces").text_color(p.text))
                    .child(text(12., p.muted, windows)),
            )
            .child(grid)
    }

    fn attention_card(&self, items: Vec<Attention>, p: Palette) -> Div {
        let data = &self.home.data;
        let mut body = v_flex().gap(px(8.));
        if items.is_empty() {
            let mut checked = vec!["battery", "disk", "temperature"];
            let mut skipped = Vec::new();
            match data.updates {
                Some(Some(_)) => checked.push("updates"),
                Some(None) => skipped.push("updates need checkupdates (pacman-contrib)"),
                None => skipped.push("still checking for updates"),
            }
            match data.firewall {
                Some(_) => checked.push("firewall"),
                None => skipped.push("firewall state is unavailable"),
            }
            body = body
                .child(text(14., p.text, "Nothing needs your attention"))
                .child(text(
                    12.,
                    p.muted,
                    format!("Checked: {}.", checked.join(", ")),
                ));
            if !skipped.is_empty() {
                body = body.child(text(
                    12.,
                    p.muted,
                    format!("Not checked: {}.", skipped.join("; ")),
                ));
            }
        } else {
            body = body.children(items.into_iter().map(|item| {
                h_flex()
                    .items_center()
                    .gap(px(12.))
                    .px(px(12.))
                    .py(px(10.))
                    .rounded(px(14.))
                    .bg(p.well)
                    .child(
                        div()
                            .size(px(34.))
                            .flex_none()
                            .flex()
                            .items_center()
                            .justify_center()
                            .rounded(px(10.))
                            .bg(p.amber_soft)
                            .child(icon(item.glyph, 17., p.amber_text)),
                    )
                    .child(
                        v_flex()
                            .min_w_0()
                            .child(text(13., p.text, item.title).font_weight(FontWeight::SEMIBOLD))
                            .child(text(12., p.muted, item.detail)),
                    )
            }));
        }
        v_flex()
            .gap(px(12.))
            .px(px(20.))
            .py(px(18.))
            .rounded(px(24.))
            .border_1()
            .border_color(p.border)
            .bg(p.card)
            .child(heading(&self.home.heading_font, 18., "Needs attention").text_color(p.text))
            .child(body)
            .when_some(data.battery, |this, (percent, discharging)| {
                let health = data
                    .battery_health
                    .map(|health| format!("Health {health}%"));
                this.child(
                    v_flex()
                        .gap(px(6.))
                        .child(
                            h_flex()
                                .justify_between()
                                .child(
                                    text(13., p.text, "Battery").font_weight(FontWeight::SEMIBOLD),
                                )
                                .child(text(
                                    12.5,
                                    p.muted,
                                    format!(
                                        "{percent}%{}",
                                        if discharging { " · on battery" } else { "" }
                                    ),
                                )),
                        )
                        .child(
                            div().h(px(6.)).w_full().rounded_full().bg(p.control).child(
                                div()
                                    .h_full()
                                    .rounded_full()
                                    .w(relative(f32::from(percent.min(100)) / 100.))
                                    .bg(if percent <= 20 { p.amber } else { p.teal }),
                            ),
                        )
                        .children(health.map(|health| text(12., p.muted, health))),
                )
            })
    }

    pub(crate) fn render_home(&self, window: &Window, cx: &mut Context<Self>) -> Div {
        let p = palette(self.light_theme);
        let content = f32::from(window.viewport_size().width) - SIDEBAR_WIDTH - 56.;
        let two_columns = content >= 760.;
        let side = if content >= 960. { 372. } else { 312. };
        let pulse_width = if two_columns {
            content - side - 18.
        } else {
            content
        };
        let workspace_width = pulse_width;
        let per_row = ((workspace_width - 40.) / 150.).floor().clamp(1., 4.) as usize;

        let attention = self.attention_items();
        let header = self.greeting_header(attention.len(), p, cx);
        let pulse = self.system_pulse(p, pulse_width < 500., cx);
        let controls = self.quick_controls(p, cx);
        let workspaces = self.workspace_tiles(p, per_row, cx);
        let attention = self.attention_card(attention, p);

        let row = |left: Div, right: Div| {
            if two_columns {
                h_flex()
                    .items_stretch()
                    .gap(px(18.))
                    .child(left)
                    .child(v_flex().w(px(side)).flex_none().child(right.flex_1()))
            } else {
                v_flex().gap(px(18.)).child(left).child(right)
            }
        };

        v_flex()
            .w_full()
            .min_h_full()
            .px(px(28.))
            .py(px(24.))
            .gap(px(18.))
            .text_color(p.text)
            .when_some(self.home.body_font.clone(), |this, font| {
                this.font_family(font)
            })
            .child(header)
            .when(self.home.power_menu, |this| {
                this.child(self.power_menu(p, cx))
            })
            .when_some(self.home.notice.clone(), |this, notice| {
                this.child(
                    text(12.5, p.amber_text, notice)
                        .px(px(14.))
                        .py(px(8.))
                        .rounded(px(12.))
                        .bg(p.amber_soft),
                )
            })
            .child(row(pulse, controls))
            .child(row(workspaces, attention))
    }

    /// Pause sampling off Home and move the sliders to the last read values.
    pub(crate) fn sync_home(&mut self, window: &mut Window, cx: &mut Context<Self>) {
        self.home
            .visible
            .store(self.page == Page::Home, Ordering::Relaxed);
        if !self.home.volume.busy()
            && let Some(percent) = self.home.data.audio.ready().map(|audio| audio.percent)
        {
            let percent = percent.round().clamp(0., 100.);
            self.home.volume_slider.update(cx, |slider, cx| {
                if slider.value().end() != percent {
                    slider.set_value(percent, window, cx);
                }
            });
        }
        if !self.home.brightness.busy()
            && let Some(percent) = self.home.data.brightness.ready().copied()
        {
            let percent = f32::from(percent).max(1.);
            self.home.brightness_slider.update(cx, |slider, cx| {
                if slider.value().end() != percent {
                    slider.set_value(percent, window, cx);
                }
            });
        }
    }
}
