#![windows_subsystem = "windows"]
mod runtime;

use runtime::{Runtime, Settings};
use std::path::PathBuf;
use std::sync::{
    atomic::{AtomicI32, Ordering},
    Mutex,
};
use std::{env, thread, time::Duration};
use tauri::webview::NewWindowResponse;
use tauri::{AppHandle, Manager, WebviewUrl, WebviewWindow, WebviewWindowBuilder, WindowEvent};

// An ordinary window close is not evidence that the diagnosis rendered.
static SMOKE_RESULT: AtomicI32 = AtomicI32::new(1);

fn finish_smoke(app: &AppHandle, code: i32) {
    SMOKE_RESULT.store(code, Ordering::SeqCst);
    app.exit(code);
}

struct Desktop {
    config: PathBuf,
    runtime: PathBuf,
    settings: Mutex<Settings>,
    process: Mutex<Option<Runtime>>,
    smoke: Option<bool>,
}

fn launcher(w: &WebviewWindow) -> Result<(), &'static str> {
    if w.label() == "main" {
        Ok(())
    } else {
        Err("window")
    }
}

#[tauri::command]
fn status(
    window: WebviewWindow,
    state: tauri::State<Desktop>,
) -> Result<serde_json::Value, &'static str> {
    launcher(&window)?;
    let s = state.settings.lock().unwrap();
    Ok(serde_json::json!({
        "settings":&*s,"smoke":state.smoke,
        "runtime":(["python.exe","python313.zip","poe2_atlas/desktop.py","poe2_atlas/web-dist/app.js","poe2_atlas/web-dist/app.css"]
           .iter().all(|p|state.runtime.join(p).is_file())),
        "build":s.build.is_file(),
        "pob":s.pob.join("lua51.dll").is_file() && s.pob.join("Data").is_dir(),
        "graphics":s.graphics.is_file(),
        "index":s.home.join("atlas_knowledge.sqlite").is_file()
    }))
}

#[tauri::command]
async fn choose(window: WebviewWindow, field: String) -> Result<(), &'static str> {
    launcher(&window)?;
    let dialog = rfd::AsyncFileDialog::new().set_parent(&window);
    let pick = match field.as_str() {
        "build" => dialog.add_filter("PoB2 XML", &["xml"]).pick_file().await,
        "graphics" => {
            dialog
                .add_filter("_SimpleGraphic.def.lua", &["lua"])
                .pick_file()
                .await
        }
        "pob" | "home" => dialog.pick_folder().await,
        _ => return Err("field"),
    };
    if let Some(selected) = pick {
        let path = selected.path().to_owned();
        let state = window.state::<Desktop>();
        let mut s = state.settings.lock().unwrap();
        match field.as_str() {
            "build" => s.build = path,
            "graphics" => s.graphics = path,
            "pob" => {
                let stub = path.join("_SimpleGraphic.def.lua");
                if stub.is_file() {
                    s.graphics = stub;
                }
                s.pob = path;
            }
            "home" => s.home = path,
            _ => unreachable!(),
        }
    }
    Ok(())
}

fn open_link(url: &tauri::Url) {
    if url.scheme() != "https"
        || !matches!(
            url.host_str(),
            Some(
                "github.com"
                    | "pathofexile2.com"
                    | "www.pathofexile.com"
                    | "poe2db.tw"
                    | "mobalytics.gg"
                    | "poe.ninja"
            )
        )
    {
        return;
    }
    let link: Vec<u16> = url.as_str().encode_utf16().chain([0]).collect();
    // SAFETY: NUL terminated HTTPS URL. No command line or shell parameters.
    unsafe {
        windows_sys::Win32::UI::Shell::ShellExecuteW(
            std::ptr::null_mut(),
            windows_sys::core::w!("open"),
            link.as_ptr(),
            std::ptr::null(),
            std::ptr::null(),
            1,
        );
    }
}

fn open_lab(app: &AppHandle, personal: bool, ru: bool) -> Result<(), &'static str> {
    let state = app.state::<Desktop>();
    let smoke = state.smoke.is_some();
    let mut slot = state.process.try_lock().map_err(|_| "busy")?;
    if slot.is_some() {
        return Err("busy");
    }
    let mut s = state.settings.lock().unwrap().clone();
    s.ru = ru;
    let (process, address) = Runtime::start(&state.runtime, &s, personal)?;
    if !smoke {
        s.save(&state.config)?;
        *state.settings.lock().unwrap() = s;
    }
    let url: tauri::Url = address.parse().map_err(|_| "startup")?;
    let origin = url.origin();
    let lang = if ru { "ru" } else { "en" };
    let mut builder = WebviewWindowBuilder::new(app, "lab", WebviewUrl::External(url))
        .title(if personal {
            "PoE2 Atlas"
        } else {
            "PoE2 Atlas · Demo"
        })
        .inner_size(1320., 890.)
        .min_inner_size(720., 510.)
        .center()
        .visible(!smoke)
        .disable_drag_drop_handler()
        .initialization_script(format!("localStorage.setItem('atlas.language','{lang}');"))
        .on_navigation(move |url| url.origin() == origin)
        .on_new_window(|url, _| {
            open_link(&url);
            NewWindowResponse::Deny
        });
    if smoke {
        builder=builder.initialization_script(
            "setInterval(()=>{if(document.querySelector('.nextMove [role=status] h3')) document.title='atlas:diagnosis';},150)")
            .on_document_title_changed(|window,title| {
                if title=="atlas:diagnosis" {finish_smoke(window.app_handle(),0);}
            });
    }
    let window = builder.build().map_err(|_| "window")?;
    *slot = Some(process);
    drop(slot);
    if let Some(main) = app.get_webview_window("main") {
        let _ = main.hide();
    }
    if !smoke {
        let _ = window.set_focus();
    }
    Ok(())
}

#[tauri::command]
async fn launch(window: WebviewWindow, personal: bool, ru: bool) -> Result<(), &'static str> {
    launcher(&window)?;
    let app = window.app_handle().clone();
    tauri::async_runtime::spawn_blocking(move || {
        let result = open_lab(&app, personal, ru);
        if result.is_err() && app.state::<Desktop>().smoke.is_some() {
            finish_smoke(&app, 2);
        }
        result
    })
    .await
    .map_err(|_| "startup")?
}

fn main() {
    let smoke = match env::args().nth(1).as_deref() {
        Some("--smoke-demo") => Some(false),
        Some("--smoke-personal") => Some(true),
        _ => None,
    };
    let app = tauri::Builder::default()
        .setup(move |app| {
            let config = app.path().app_config_dir()?.join("desktop.json");
            let runtime = env::current_exe()?.parent().unwrap().join("runtime");
            let settings = Mutex::new(Settings::load(&config));
            app.manage(Desktop {
                config,
                runtime,
                settings,
                process: Mutex::new(None),
                smoke,
            });
            if smoke.is_none() {
                app.get_webview_window("main").unwrap().show()?;
            }
            let handle = app.handle().clone();
            thread::spawn(move || {
                for tick in 1.. {
                    thread::sleep(Duration::from_secs(1));
                    if smoke.is_some() && tick >= 75 {
                        finish_smoke(&handle, 3);
                        break;
                    }
                    let state = handle.state::<Desktop>();
                    let exited =
                        state.process.try_lock().ok().is_some_and(|mut slot| {
                            slot.as_mut().is_some_and(|child| !child.alive())
                        });
                    if exited {
                        if smoke.is_some() {
                            finish_smoke(&handle, 4);
                            break;
                        }
                        if let Some(main) = handle.get_webview_window("main") {
                            let _ = main.eval("window.backendStopped()");
                        }
                        if let Some(lab) = handle.get_webview_window("lab") {
                            let _ = lab.close();
                        }
                    }
                }
            });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![status, choose, launch])
        .on_window_event(|w, event| {
            if matches!(event, WindowEvent::Destroyed) && w.label() == "lab" {
                w.state::<Desktop>().process.lock().unwrap().take();
                if let Some(main) = w.get_webview_window("main") {
                    let _ = main.show();
                    let _ = main.set_focus();
                }
            }
        })
        .build(tauri::generate_context!())
        .expect("Atlas Desktop startup failed");
    let code = app.run_return(|app, event| {
        if matches!(event, tauri::RunEvent::Exit) {
            app.state::<Desktop>().process.lock().unwrap().take();
        }
    });
    std::process::exit(if smoke.is_some() {
        SMOKE_RESULT.load(Ordering::SeqCst)
    } else {
        code
    });
}
