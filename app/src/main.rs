#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use std::process::Command;
use tauri::{AppHandle, Manager};

/// Startet die gepackte Engine und gibt ihre JSON-Antwort zurück.
fn run_engine(app: &AppHandle, input: &str, output: &str) -> Result<String, String> {
    let exe = if cfg!(windows) { "cnvrtr_core.exe" } else { "cnvrtr_core" };
    let path = app.path().resource_dir().map_err(|e| e.to_string())?
        .join("payload").join("cnvrtr_core").join(exe);
    let mut command = Command::new(&path);
    command.args([input, output]);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x0800_0000); // kein Konsolenfenster
    }
    let out = command.output().map_err(|e| format!("{}: {e}", path.display()))?;
    let text = String::from_utf8_lossy(&out.stdout).trim().to_string();
    if out.status.success() { Ok(text) } else { Err(format!("{text} {}", String::from_utf8_lossy(&out.stderr))) }
}

#[tauri::command]
async fn convert(app: AppHandle, input: String, output: String) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move || run_engine(&app, &input, &output))
        .await.map_err(|e| e.to_string())?
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![convert])
        .setup(|app| {
            // Selbsttest ohne Klicks: CNVRTR_SMOKE="eingabe|ausgabe"
            if let Ok(spec) = std::env::var("CNVRTR_SMOKE") {
                let handle = app.handle().clone();
                std::thread::spawn(move || {
                    let (input, output) = spec.split_once('|').expect("eingabe|ausgabe");
                    let result = run_engine(&handle, input, output);
                    println!("{result:?}");
                    handle.exit(if result.is_ok() { 0 } else { 1 });
                });
            }
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("App-Start fehlgeschlagen");
}
