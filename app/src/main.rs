#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use serde_json::{json, Value};
use std::io::{BufRead, BufReader, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use tauri::{ipc::Request, AppHandle, Emitter, Manager, State};
use tauri_plugin_opener::OpenerExt;

const KEY_SERVICE: &str = "com.adminwerk.cnvrtr.universal";
const KEY_ACCOUNTS: [&str; 5] = ["anthropic", "openAI", "grok", "gemini", "openRouter"];
const DOCUMENT_TYPES: [&str; 4] = ["docx", "rtf", "odt", "pdf"];

/// Der laufende Auftrag, damit die Oberfläche ihn abbrechen kann.
#[derive(Default)]
struct Job {
    child: Arc<Mutex<Option<Child>>>,
    stdin: Mutex<Option<ChildStdin>>,
    cancelled: AtomicBool,
}

static TEMP_COUNTER: AtomicU64 = AtomicU64::new(0);

fn engine_path(app: &AppHandle) -> Result<PathBuf, String> {
    let exe = if cfg!(windows) { "cnvrtr_core.exe" } else { "cnvrtr_core" };
    Ok(app.path().resource_dir().map_err(|e| e.to_string())?.join("payload").join("cnvrtr_core").join(exe))
}

/// Startet die Engine. Der Auftrag geht über stdin, der API-Schlüssel über die Umgebung:
/// Beides taucht so nicht in der Prozessliste auf.
fn run_engine(app: &AppHandle, job: Option<&Job>, request: &Value, api_key: Option<String>) -> Result<Value, String> {
    let path = engine_path(app)?;
    let mut command = Command::new(&path);
    command.arg("--request").stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
    if let Ok(dir) = app.path().app_data_dir() {
        command.env("CNVRTR_DATA_DIR", dir);
    }
    if let Some(key) = api_key {
        command.env("CNVRTR_AI_KEY", key);
    }
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x0800_0000); // kein Konsolenfenster
    }
    let mut child = command.spawn().map_err(|e| format!("{}: {e}", path.display()))?;
    let mut stdin = child.stdin.take().ok_or("Kein stdin")?;
    let stdout = child.stdout.take().ok_or("Kein stdout")?;
    let mut stderr = child.stderr.take().ok_or("Kein stderr")?;
    writeln!(stdin, "{request}").map_err(|e| e.to_string())?;
    stdin.flush().map_err(|e| e.to_string())?;
    let errors = std::thread::spawn(move || {
        let mut text = String::new();
        let _ = stderr.read_to_string(&mut text);
        text
    });

    let shared = job.map(|job| {
        job.cancelled.store(false, Ordering::SeqCst);
        *job.stdin.lock().unwrap() = Some(stdin);
        job.child.clone()
    });
    let local = Arc::new(Mutex::new(None));
    let holder = shared.unwrap_or(local);
    *holder.lock().unwrap() = Some(child);

    let mut last = None;
    for line in BufReader::new(stdout).lines() {
        let line = line.map_err(|e| e.to_string())?;
        match serde_json::from_str::<Value>(&line) {
            Ok(value) if value.get("event").is_some() => {
                let _ = app.emit("engine-progress", value);
            }
            Ok(value) => last = Some(value),
            Err(_) => {}
        }
    }
    let child = holder.lock().unwrap().take();
    if let Some(mut child) = child {
        let _ = child.wait();
    }
    if let Some(job) = job {
        *job.stdin.lock().unwrap() = None;
        if job.cancelled.load(Ordering::SeqCst) {
            return Err("cancelled".into());
        }
    }
    let result = last.ok_or_else(|| format!("Engine ohne Antwort: {}", errors.join().unwrap_or_default().trim()))?;
    if result["ok"].as_bool() == Some(true) {
        Ok(result)
    } else {
        Err(result.to_string())
    }
}

fn key_entry(account: &str) -> Result<keyring::Entry, String> {
    if !KEY_ACCOUNTS.contains(&account) {
        return Err("Unbekannter Anbieter".into());
    }
    keyring::Entry::new(KEY_SERVICE, account).map_err(|e| e.to_string())
}

fn key_for(request: &Value) -> Option<String> {
    let ai = request.get("ai")?;
    if ai["enabled"].as_bool() != Some(true) {
        return None;
    }
    let account = match ai["method"].as_str()? {
        "openRouter" => "openRouter",
        "direct" => ai["provider"].as_str()?,
        _ => return None,
    };
    key_entry(account).ok()?.get_password().ok()
}

fn temp_dir(app: &AppHandle) -> Result<PathBuf, String> {
    let dir = app.path().app_cache_dir().map_err(|e| e.to_string())?.join("tmp");
    std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    Ok(dir)
}

fn new_temp(app: &AppHandle, extension: &str) -> Result<PathBuf, String> {
    if !["png", "pdf"].contains(&extension) {
        return Err("Dateityp nicht erlaubt".into());
    }
    let number = TEMP_COUNTER.fetch_add(1, Ordering::SeqCst);
    Ok(temp_dir(app)?.join(format!("{}-{number}.{extension}", std::process::id())))
}

#[tauri::command]
async fn engine(app: AppHandle, request: Value) -> Result<Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let key = key_for(&request);
        let job = app.state::<Job>();
        run_engine(&app, Some(job.inner()), &request, key)
    })
    .await
    .map_err(|e| e.to_string())?
}

/// Sprachpakete: unabhängig vom laufenden Umwandlungsauftrag.
#[tauri::command]
async fn engine_side(app: AppHandle, request: Value) -> Result<Value, String> {
    tauri::async_runtime::spawn_blocking(move || run_engine(&app, None, &request, None))
        .await
        .map_err(|e| e.to_string())?
}

#[tauri::command]
fn cancel(job: State<Job>) {
    job.cancelled.store(true, Ordering::SeqCst);
    if let Some(child) = job.child.lock().unwrap().as_mut() {
        let _ = child.kill();
    }
}

#[tauri::command]
fn skip_ai(job: State<Job>) -> Result<(), String> {
    if let Some(stdin) = job.stdin.lock().unwrap().as_mut() {
        writeln!(stdin, "skip-ai").map_err(|e| e.to_string())?;
        stdin.flush().map_err(|e| e.to_string())?;
    }
    Ok(())
}

#[tauri::command]
fn set_api_key(account: String, key: String) -> Result<(), String> {
    key_entry(&account)?.set_password(&key).map_err(|e| e.to_string())
}

#[tauri::command]
fn has_api_key(account: String) -> Result<bool, String> {
    match key_entry(&account)?.get_password() {
        Ok(_) => Ok(true),
        Err(keyring::Error::NoEntry) => Ok(false),
        Err(e) => Err(e.to_string()),
    }
}

#[tauri::command]
fn delete_api_key(account: String) -> Result<(), String> {
    match key_entry(&account)?.delete_credential() {
        Ok(_) | Err(keyring::Error::NoEntry) => Ok(()),
        Err(e) => Err(e.to_string()),
    }
}

#[tauri::command]
fn temp_path(app: AppHandle, extension: String) -> Result<String, String> {
    Ok(new_temp(&app, &extension)?.to_string_lossy().into_owned())
}

/// Bild aus der Zwischenablage als Rohdaten, damit große Bilder nicht als JSON reisen.
#[tauri::command]
fn write_temp_png(app: AppHandle, request: Request) -> Result<String, String> {
    let tauri::ipc::InvokeBody::Raw(data) = request.body() else {
        return Err("Rohdaten erwartet".into());
    };
    let path = new_temp(&app, "png")?;
    std::fs::write(&path, data).map_err(|e| e.to_string())?;
    Ok(path.to_string_lossy().into_owned())
}

#[tauri::command]
fn remove_temp(app: AppHandle, path: String) -> Result<(), String> {
    let path = PathBuf::from(path);
    // Nur eigene Zwischendateien: Die Oberfläche darf hierüber nichts anderes löschen.
    if path.parent() == Some(temp_dir(&app)?.as_path()) {
        let _ = std::fs::remove_file(path);
    }
    Ok(())
}

fn is_document(path: &Path) -> bool {
    path.extension().and_then(|e| e.to_str()).is_some_and(|e| DOCUMENT_TYPES.contains(&e.to_lowercase().as_str()))
}

#[tauri::command]
fn open_document(app: AppHandle, path: String) -> Result<(), String> {
    // Nur Dokumente: Der Aufruf startet das zugehörige Programm, er darf nichts Ausführbares öffnen.
    if !is_document(Path::new(&path)) {
        return Err("Dateityp nicht erlaubt".into());
    }
    app.opener().open_path(path, None::<&str>).map_err(|e| e.to_string())
}

#[tauri::command]
fn reveal_document(app: AppHandle, path: String) -> Result<(), String> {
    app.opener().reveal_item_in_dir(path).map_err(|e| e.to_string())
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .manage(Job::default())
        .invoke_handler(tauri::generate_handler![
            engine, engine_side, cancel, skip_ai, set_api_key, has_api_key, delete_api_key,
            temp_path, write_temp_png, remove_temp, open_document, reveal_document
        ])
        .setup(|app| {
            // Reste eines abgestürzten Laufs: Zwischendateien können Dokumentinhalte enthalten.
            if let Ok(dir) = temp_dir(app.handle()) {
                let _ = std::fs::remove_dir_all(&dir);
            }
            // Selbsttest ohne Klicks: CNVRTR_SMOKE="eingabe|ausgabe"
            if let Ok(spec) = std::env::var("CNVRTR_SMOKE") {
                let handle = app.handle().clone();
                std::thread::spawn(move || {
                    let (input, output) = spec.split_once('|').expect("eingabe|ausgabe");
                    let request = json!({"inputs": [input], "output": output, "format": output.rsplit('.').next()});
                    let result = run_engine(&handle, None, &request, None);
                    println!("{result:?}");
                    handle.exit(if result.is_ok() { 0 } else { 1 });
                });
            }
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("App-Start fehlgeschlagen");
}
