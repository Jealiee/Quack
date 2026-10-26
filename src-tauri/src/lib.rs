use std::io::Write;
use std::path::PathBuf;
use std::process::{Command, Stdio};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

use serde_json::json;
use tauri::{AppHandle, Emitter, Manager, PhysicalPosition, State, WebviewWindow, WindowEvent};
use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri_plugin_sql::{Migration, MigrationKind};

#[cfg(target_os = "linux")]
use cairo::{RectangleInt, Region};
#[cfg(target_os = "linux")]
use gtk::prelude::WidgetExt;
#[cfg(target_os = "windows")]
use raw_window_handle::{HasWindowHandle, RawWindowHandle};

#[cfg(target_os = "windows")]
use std::sync::atomic::{AtomicIsize, Ordering};

#[cfg(target_os = "windows")]
static ORIGINAL_OVERLAY_WNDPROC: AtomicIsize = AtomicIsize::new(0);

#[cfg(target_os = "windows")]
static OVERLAY_MENU_OPEN: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

static ALLOW_APP_EXIT: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

#[derive(Default)]
struct PendingDuckActions(Mutex<PendingDuckState>);

#[derive(Default)]
struct PendingDuckState {
    actions: Vec<String>,
    dashboard_ready: bool,
}

#[derive(serde::Serialize, serde::Deserialize)]
struct SavedOverlayPosition { x: i32, y: i32 }

#[cfg(target_os = "windows")]
#[repr(C)]
struct Win32Rect {
    left: i32,
    top: i32,
    right: i32,
    bottom: i32,
}

#[cfg(target_os = "windows")]
#[link(name = "user32")]
unsafe extern "system" {
    fn CallWindowProcW(
        previous: isize,
        window: isize,
        message: u32,
        w_param: usize,
        l_param: isize,
    ) -> isize;
    fn DefWindowProcW(window: isize, message: u32, w_param: usize, l_param: isize) -> isize;
    fn GetClientRect(window: isize, rectangle: *mut Win32Rect) -> i32;
    fn GetWindowRect(window: isize, rectangle: *mut Win32Rect) -> i32;
    fn GetLastInputInfo(last_input: *mut LastInputInfo) -> i32;
    fn SetWindowLongPtrW(window: isize, index: i32, value: isize) -> isize;
}

#[cfg(target_os = "windows")]
#[repr(C)]
struct LastInputInfo {
    cb_size: u32,
    dw_time: u32,
}

#[cfg(target_os = "windows")]
#[link(name = "kernel32")]
unsafe extern "system" {
    fn GetTickCount() -> u32;
}

struct ActivityTracker {
    active_since: Option<Instant>,
    accumulated_seconds: u64,
    last_sample: Instant,
}

impl ActivityTracker {
    fn new() -> Self {
        let now = Instant::now();
        Self {
            active_since: Some(now),
            accumulated_seconds: 0,
            last_sample: now,
        }
    }

    #[cfg(not(target_os = "windows"))]
    fn set_focused(&mut self, focused: bool) {
        if focused {
            if self.active_since.is_none() {
                self.active_since = Some(Instant::now());
            }
        } else if let Some(started) = self.active_since.take() {
            self.accumulated_seconds += started.elapsed().as_secs();
        }
    }

    #[cfg(target_os = "windows")]
    fn set_focused(&mut self, _focused: bool) {
        // Windows uses system user-activity sampling rather than dashboard
        // focus, so using another window does not stop screen-time tracking.
    }

    fn reset(&mut self) {
        self.accumulated_seconds = 0;
        let now = Instant::now();
        self.active_since = Some(now);
        self.last_sample = now;
    }

    #[cfg(target_os = "windows")]
    fn sample_windows_activity(&mut self) {
        let now = Instant::now();
        let elapsed = now.duration_since(self.last_sample).as_secs();
        self.last_sample = now;
        let mut input = LastInputInfo {
            cb_size: std::mem::size_of::<LastInputInfo>() as u32,
            dw_time: 0,
        };
        let active = unsafe { GetLastInputInfo(&mut input) != 0 };
        let idle_millis = if active {
            unsafe { GetTickCount().wrapping_sub(input.dw_time) }
        } else {
            u32::MAX
        };
        // Five minutes of no input is treated as an inactive/sleeping session.
        // This is a wellbeing estimate, not a forensic usage meter.
        if active && idle_millis < 5 * 60 * 1000 {
            self.accumulated_seconds += elapsed;
        }
    }

    fn seconds(&mut self) -> u64 {
        #[cfg(target_os = "windows")]
        self.sample_windows_activity();
        #[cfg(not(target_os = "windows"))]
        let _ = &self.last_sample;
        #[cfg(not(target_os = "windows"))]
        {
            self.accumulated_seconds
                + self
                    .active_since
                    .map(|started| started.elapsed().as_secs())
                    .unwrap_or(0)
        }
        #[cfg(target_os = "windows")]
        {
            self.accumulated_seconds
        }
    }
}

#[tauri::command]
fn screen_time_scope() -> &'static str {
    #[cfg(target_os = "windows")]
    {
        return "Windows user activity while Quack is running";
    }
    #[cfg(target_os = "linux")]
    {
        return "Focused Quack window (Linux fallback)";
    }
    #[cfg(not(any(target_os = "windows", target_os = "linux")))]
    {
        "Focused Quack window"
    }
}

fn overlay(app: &AppHandle) -> Result<WebviewWindow, String> {
    app.get_webview_window("overlay")
        .ok_or_else(|| "overlay window is not available".to_owned())
}

fn place_overlay(window: &WebviewWindow) -> Result<(), String> {
    if let Ok(app_dir) = window.app_handle().path().app_config_dir() {
        let path = app_dir.join("overlay-position.json");
        if let Ok(content) = std::fs::read_to_string(path) {
            if let Ok(saved) = serde_json::from_str::<SavedOverlayPosition>(&content) {
                if window.set_position(PhysicalPosition::new(saved.x, saved.y)).is_ok() {
                    return Ok(());
                }
            }
        }
    }
    let monitor = window
        .primary_monitor()
        .map_err(|error| error.to_string())?
        .ok_or_else(|| "no primary monitor is available".to_owned())?;
    let size = window.outer_size().map_err(|error| error.to_string())?;
    let monitor_position = monitor.position();
    let monitor_size = monitor.size();
    let x = monitor_position.x + 24;
    let y = monitor_position.y + monitor_size.height as i32 - size.height as i32 - 24;

    window
        .set_position(PhysicalPosition::new(x, y))
        .map_err(|error| error.to_string())
}

fn save_overlay_position(window: &WebviewWindow) -> Result<(), String> {
    let position = window.outer_position().map_err(|error| error.to_string())?;
    let directory = window.app_handle().path().app_config_dir().map_err(|error| error.to_string())?;
    std::fs::create_dir_all(&directory).map_err(|error| error.to_string())?;
    std::fs::write(directory.join("overlay-position.json"), serde_json::to_vec(&SavedOverlayPosition { x: position.x, y: position.y }).map_err(|error| error.to_string())?)
        .map_err(|error| error.to_string())
}

#[cfg(target_os = "windows")]
unsafe extern "system" fn overlay_wnd_proc(
    window: isize,
    message: u32,
    w_param: usize,
    l_param: isize,
) -> isize {
    const WM_NCHITTEST: u32 = 0x0084;
    const HTTRANSPARENT: isize = -1;
    if message == WM_NCHITTEST {
        let mut client = Win32Rect {
            left: 0,
            top: 0,
            right: 0,
            bottom: 0,
        };
        let mut frame = Win32Rect {
            left: 0,
            top: 0,
            right: 0,
            bottom: 0,
        };
        if GetClientRect(window, &mut client) != 0 && GetWindowRect(window, &mut frame) != 0 {
            let screen_x = (l_param as i32 & 0xffff) as i16 as i32;
            let screen_y = ((l_param as i32 >> 16) & 0xffff) as i16 as i32;
            let x = screen_x - frame.left;
            let y = screen_y - frame.top;
            let width = client.right - client.left;
            let height = client.bottom - client.top;
            let center_x = width as f64 / 2.0;
            let center_y = height as f64 / 2.0;
            let duck_hit = ((x as f64 - center_x) / 48.0).powi(2)
                + ((y as f64 - center_y) / 47.0).powi(2) <= 1.0;
            let action_hit = OVERLAY_MENU_OPEN.load(Ordering::Acquire)
                && ((x >= 64 && x <= 196 && y >= 0 && y <= 52)
                    || (x >= 0 && x <= 132 && y >= height - 62 && y <= height)
                    || (x >= width - 132 && x <= width && y >= height - 62 && y <= height));
            if !duck_hit && !action_hit {
                return HTTRANSPARENT;
            }
        }
    }

    let previous = ORIGINAL_OVERLAY_WNDPROC.load(Ordering::Acquire);
    if previous != 0 {
        CallWindowProcW(previous, window, message, w_param, l_param)
    } else {
        DefWindowProcW(window, message, w_param, l_param)
    }
}

#[cfg(target_os = "windows")]
fn apply_windows_overlay_input_hook(window: &WebviewWindow) -> Result<(), String> {
    let handle = window.window_handle().map_err(|error| error.to_string())?;
    let RawWindowHandle::Win32(handle) = handle.as_raw() else {
        return Err("The overlay does not expose a Win32 window handle.".to_owned());
    };
    if ORIGINAL_OVERLAY_WNDPROC.load(Ordering::Acquire) == 0 {
        let previous = unsafe {
            SetWindowLongPtrW(
                handle.hwnd.get(),
                -4,
                overlay_wnd_proc as *const () as isize,
            )
        };
        if previous == 0 {
            return Err("Could not install the native overlay hit-test hook.".to_owned());
        }
        ORIGINAL_OVERLAY_WNDPROC.store(previous, Ordering::Release);
    }
    Ok(())
}

#[cfg(target_os = "linux")]
fn apply_linux_overlay_region_on_main_thread(
    window: &WebviewWindow,
    width: i32,
    height: i32,
) -> Result<(), String> {
    let gtk_window = window.gtk_window().map_err(|error| error.to_string())?;
    let region = Region::create();
    let center_x = width as f64 / 2.0;
    let center_y = height as f64 * 0.58;
    let radius_x = width as f64 * 0.43;
    let radius_y = height as f64 * 0.42;
    for y in 0..height {
        let normalized_y = (y as f64 + 0.5 - center_y) / radius_y;
        if normalized_y.abs() > 1.0 {
            continue;
        }
        let half_width = radius_x * (1.0 - normalized_y * normalized_y).sqrt();
        let left = (center_x - half_width).floor() as i32;
        let right = (center_x + half_width).ceil() as i32;
        if right > left {
            region
                .union_rectangle(&RectangleInt::new(left, y, right - left, 1))
                .map_err(|error| error.to_string())?;
        }
    }
    gtk_window.input_shape_combine_region(Some(&region));
    Ok(())
}

#[cfg(target_os = "linux")]
fn apply_linux_overlay_region(window: &WebviewWindow) -> Result<(), String> {
    let size = window.inner_size().map_err(|error| error.to_string())?;
    let width = i32::try_from(size.width).map_err(|_| "Overlay width is too large.".to_owned())?;
    let height =
        i32::try_from(size.height).map_err(|_| "Overlay height is too large.".to_owned())?;
    let (sender, receiver) = std::sync::mpsc::channel();
    let target = window.clone();
    window
        .run_on_main_thread(move || {
            let _ = sender.send(apply_linux_overlay_region_on_main_thread(
                &target, width, height,
            ));
        })
        .map_err(|error| error.to_string())?;
    receiver.recv().map_err(|error| error.to_string())?
}

fn apply_overlay_input_region(window: &WebviewWindow) -> Result<(), String> {
    #[cfg(target_os = "windows")]
    {
        return apply_windows_overlay_input_hook(window);
    }
    #[cfg(target_os = "linux")]
    {
        return apply_linux_overlay_region(window);
    }
    #[cfg(not(any(target_os = "windows", target_os = "linux")))]
    {
        let _ = window;
        Ok(())
    }
}

#[tauri::command]
fn show_overlay(app: AppHandle) -> Result<(), String> {
    let window = overlay(&app)?;
    place_overlay(&window)?;
    // Keep the window interactive by default. The transparent window/webview
    // hit-test path lets the duck receive input while transparent pixels pass
    // through on platforms that support layered-window hit testing.
    window
        .set_ignore_cursor_events(false)
        .map_err(|error| error.to_string())?;
    window.show().map_err(|error| error.to_string())?;
    // Native input shaping is best effort. Wayland and unsupported window
    // managers retain the explicit whole-window click-through fallback.
    let _ = apply_overlay_input_region(&window);
    Ok(())
}

#[tauri::command]
fn hide_overlay(app: AppHandle) -> Result<(), String> {
    let window = overlay(&app)?;
    let _ = save_overlay_position(&window);
    window.hide().map_err(|error| error.to_string())
}

#[tauri::command]
fn save_current_overlay_position(app: AppHandle) -> Result<(), String> {
    save_overlay_position(&overlay(&app)?)
}

#[tauri::command]
fn route_duck_action(app: AppHandle, action: String, pending: State<'_, PendingDuckActions>) -> Result<(), String> {
    if !matches!(action.as_str(), "create-task" | "import-medical-document" | "start-break") {
        return Err("Unknown duck action".to_owned());
    }
    let main = app.get_webview_window("main").ok_or_else(|| "main window is unavailable".to_owned())?;
    if let Ok(mut state) = pending.0.lock() {
        state.actions.push(action.clone());
    }
    let _ = main.show();
    let _ = main.unminimize();
    let _ = main.set_focus();
    if pending.0.lock().map(|state| state.dashboard_ready).unwrap_or(false) {
        drain_duck_actions(&app, &pending)
    } else {
        Ok(())
    }
}

fn drain_duck_actions(app: &AppHandle, pending: &State<'_, PendingDuckActions>) -> Result<(), String> {
    let actions = pending.0.lock().map_err(|_| "duck action queue unavailable".to_owned())?.actions.drain(..).collect::<Vec<_>>();
    for action in actions {
        app.emit_to("main", "duck-menu-action", action).map_err(|error| error.to_string())?;
    }
    Ok(())
}

#[tauri::command]
fn dashboard_ready(app: AppHandle, pending: State<'_, PendingDuckActions>) -> Result<(), String> {
    pending.0.lock().map_err(|_| "duck action queue unavailable".to_owned())?.dashboard_ready = true;
    drain_duck_actions(&app, &pending)
}

#[tauri::command]
fn set_overlay_interactive(app: AppHandle, interactive: bool) -> Result<(), String> {
    overlay(&app)?
        .set_ignore_cursor_events(!interactive)
        .map_err(|error| error.to_string())
}

#[tauri::command]
fn set_overlay_menu_open(open: bool) {
    #[cfg(target_os = "windows")]
    OVERLAY_MENU_OPEN.store(open, Ordering::Release);
    #[cfg(not(target_os = "windows"))]
    let _ = open;
}

#[tauri::command]
fn reset_active_screen_session(tracker: State<'_, Mutex<ActivityTracker>>) -> Result<(), String> {
    tracker
        .lock()
        .map_err(|_| "activity tracker is unavailable".to_owned())?
        .reset();
    Ok(())
}

#[tauri::command]
fn active_screen_seconds(tracker: State<'_, Mutex<ActivityTracker>>) -> Result<u64, String> {
    Ok(tracker
        .lock()
        .map_err(|_| "activity tracker is unavailable".to_owned())?
        .seconds())
}

#[tauri::command]
fn parse_medical_document(
    app: AppHandle,
    content: String,
    format: String,
    source_name: String,
    encoded: Option<bool>,
) -> Result<serde_json::Value, String> {
    let bundled_script = app
        .path()
        .resource_dir()
        .map_err(|error| error.to_string())?
        .join("parser")
        .join("service.py");
    let development_script = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("..")
        .join("parser")
        .join("service.py");
    let script = if bundled_script.exists() {
        bundled_script
    } else {
        development_script
    };
    let sidecar_name = if cfg!(windows) {
        "quack-parser.exe"
    } else {
        "quack-parser"
    };
    let bundled_sidecar = app
        .path()
        .resource_dir()
        .map_err(|error| error.to_string())?
        .join("parser")
        .join("sidecar")
        .join(sidecar_name);
    if !script.exists() && !bundled_sidecar.exists() {
        return Err(
            "The local parser service is not bundled or available in the development tree."
                .to_owned(),
        );
    }
    let mut command = if bundled_sidecar.exists() {
        let sidecar = Command::new(bundled_sidecar);
        sidecar
    } else {
        let interpreter = if cfg!(windows) { "python" } else { "python3" };
        let mut python = Command::new(interpreter);
        python.arg(script);
        python
    };
    let mut child = command
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|error| format!("Could not start local parser: {error}"))?;
    let request = json!({ "content": content, "format": format, "sourceName": source_name, "base64": encoded.unwrap_or(false) });
    child
        .stdin
        .as_mut()
        .ok_or_else(|| "Could not open parser input.".to_owned())?
        .write_all(request.to_string().as_bytes())
        .map_err(|error| error.to_string())?;
    let deadline = Instant::now() + Duration::from_secs(30);
    loop {
        if child
            .try_wait()
            .map_err(|error| error.to_string())?
            .is_some()
        {
            break;
        }
        if Instant::now() >= deadline {
            let _ = child.kill();
            return Err("The local parser exceeded the 30-second safety limit.".to_owned());
        }
        thread::sleep(Duration::from_millis(25));
    }
    let output = child
        .wait_with_output()
        .map_err(|error| error.to_string())?;
    if !output.status.success() {
        let detail = String::from_utf8_lossy(&output.stdout);
        return Err(if detail.is_empty() {
            String::from_utf8_lossy(&output.stderr).to_string()
        } else {
            detail.to_string()
        });
    }
    serde_json::from_slice(&output.stdout)
        .map_err(|error| format!("Invalid parser response: {error}"))
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .manage(Mutex::new(ActivityTracker::new()))
        .manage(PendingDuckActions::default())
        .plugin(tauri_plugin_notification::init())
        .plugin(
            tauri_plugin_sql::Builder::default()
                .add_migrations(
                    "sqlite:quack.db",
                    vec![Migration {
                        version: 1,
                        description: "create local Quack schema",
                        sql: include_str!("../../db/migrations/001_initial.sql"),
                        kind: MigrationKind::Up,
                    }],
                )
                .build(),
        )
        .invoke_handler(tauri::generate_handler![
            show_overlay,
            hide_overlay,
            save_current_overlay_position,
            set_overlay_interactive,
            set_overlay_menu_open,
            route_duck_action,
            dashboard_ready,
            reset_active_screen_session,
            active_screen_seconds,
            screen_time_scope,
            parse_medical_document
        ])
        .setup(|app| {
            let open_dashboard = MenuItem::with_id(app, "open-dashboard", "Open Dashboard", true, None::<&str>)?;
            let show_duck = MenuItem::with_id(app, "show-duck", "Show Duck", true, None::<&str>)?;
            let hide_duck = MenuItem::with_id(app, "hide-duck", "Hide Duck", true, None::<&str>)?;
            let exit_quack = MenuItem::with_id(app, "exit-quack", "Exit Quack", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&open_dashboard, &show_duck, &hide_duck, &exit_quack])?;
            TrayIconBuilder::new()
                .menu(&menu)
                .tooltip("Quack")
                .show_menu_on_left_click(false)
                .on_menu_event(|app, event| match event.id().as_ref() {
                    "open-dashboard" => {
                        if let Some(window) = app.get_webview_window("main") {
                            let _ = window.show();
                            let _ = window.unminimize();
                            let _ = window.set_focus();
                        }
                    }
                    "show-duck" => { let _ = show_overlay(app.clone()); }
                    "hide-duck" => { let _ = hide_overlay(app.clone()); }
                    "exit-quack" => {
                        ALLOW_APP_EXIT.store(true, std::sync::atomic::Ordering::Release);
                        let _ = app.exit(0);
                    }
                    _ => {}
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click { button: MouseButton::Left, button_state: MouseButtonState::Up, .. } = event {
                        if let Some(window) = tray.app_handle().get_webview_window("main") {
                            let _ = window.show();
                            let _ = window.unminimize();
                            let _ = window.set_focus();
                        }
                    }
                })
                .build(app)?;
            Ok(())
        })
        .on_window_event(|window, event| {
            if window.label() == "main" {
                if let WindowEvent::CloseRequested { api, .. } = event {
                    if !ALLOW_APP_EXIT.load(std::sync::atomic::Ordering::Acquire) {
                        api.prevent_close();
                        let _ = window.hide();
                        return;
                    }
                }
                if let WindowEvent::Focused(focused) = event {
                    if let Some(tracker) = window.try_state::<Mutex<ActivityTracker>>() {
                        if let Ok(mut tracker) = tracker.lock() {
                            tracker.set_focused(*focused);
                        }
                    }
                }
            }
            if window.label() == "overlay" && matches!(event, WindowEvent::CloseRequested { .. }) {
                if let Some(overlay_window) = window.app_handle().get_webview_window("overlay") {
                    let _ = save_overlay_position(&overlay_window);
                }
                let _ = window.hide();
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running Quack");
}
