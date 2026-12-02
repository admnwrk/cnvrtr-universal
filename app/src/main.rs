#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use serde_json::{json, Value};
use std::io::{BufRead, BufReader, Read, Write};
use std::collections::HashSet;
use std::path::{Component, Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use base64::Engine as _;
use tauri::{ipc::Request, AppHandle, Emitter, Manager, RunEvent, State};
use tauri_plugin_opener::OpenerExt;

/// Derselbe Schlüssel wie in der Mac-App: Ein Unterstützer-Code gilt für beide.
const SUPPORTER_KEY: &str = "tgIvuiUxBav0JM+Vxt2qADI5+gpo9qSRhFxRu/QZyBo=";
/// Feste Ziele: Die Oberfläche wählt nur per Name, sie kann keine beliebige Adresse öffnen.
const LINKS: [(&str, &str); 4] = [
    ("donate", "https://adminwerk.com/en/programme/cnvrtr/#unterstuetzen"),
    ("website", "https://adminwerk.com/en/programme/cnvrtr/"),
    ("source", "https://github.com/admnwrk/cnvrtr-universal"),
    ("email", "mailto:post@adminwerk.com"),
];
const DOCUMENT_TYPES: [&str; 4] = ["docx", "rtf", "odt", "pdf"];
const INPUT_TYPES: [&str; 7] = ["pdf", "png", "jpg", "jpeg", "tif", "tiff", "bmp"];
const MAX_TEMP_BYTES: usize = 200 * 1024 * 1024;

/// Ergebnisse dieses Programmlaufs: Nur sie darf die Oberfläche öffnen oder im Ordner zeigen.
#[derive(Default)]
struct Outputs(Mutex<HashSet<PathBuf>>);

fn extension(path: &Path) -> String {
    path.extension().and_then(|e| e.to_str()).unwrap_or_default().to_lowercase()
}

/// Nur absolute, lokale Pfade ohne „..“. Netzwerkpfade würden unter Windows Anmeldedaten verraten.
fn local_path(value: &Value, what: &str) -> Result<PathBuf, String> {
    let text = value.as_str().ok_or(format!("{what}: Pfad fehlt"))?;
    if text.starts_with("\\\\") || text.starts_with("//") {
        return Err(format!("{what}: Netzwerkpfade sind nicht erlaubt"));
    }
    let path = PathBuf::from(text);
    if !path.is_absolute() || path.components().any(|c| matches!(c, Component::ParentDir | Component::CurDir)) {
        return Err(format!("{what}: ungültiger Pfad"));
    }
    Ok(path)
}

fn target_file(value: &Value, allowed: &[&str]) -> Result<(), String> {
    let path = local_path(value, "Ziel")?;
    if !allowed.contains(&extension(&path).as_str()) {
        return Err("Ziel: Dateityp nicht erlaubt".into());
    }
    if !path.parent().is_some_and(Path::is_dir) {
        return Err("Ziel: Ordner nicht gefunden".into());
    }
    Ok(())
}

/// Prüft Aufträge der Oberfläche, bevor die Engine sie sieht. Auch bei einer Lücke in der
/// Oberfläche lassen sich so nur Dokumente lesen und schreiben, keine beliebigen Dateien.
fn check_request(request: &Value, side: bool) -> Result<(), String> {
    let action = request.get("action").and_then(Value::as_str).unwrap_or("convert");
    match (side, action) {
        (true, "languages" | "download_language") => return Ok(()),
        (false, "convert" | "merge") => {}
        _ => return Err(format!("Aktion nicht erlaubt: {action}")),
    }
    let inputs = request.get("inputs").and_then(Value::as_array).filter(|a| !a.is_empty()).ok_or("Keine Eingaben")?;
    let input_types: &[&str] = if action == "merge" { &["pdf"] } else { &INPUT_TYPES };
    for input in inputs {
        let path = local_path(input, "Eingabe")?;
        if !input_types.contains(&extension(&path).as_str()) || !path.is_file() {
            return Err(format!("Eingabe nicht erlaubt: {}", path.display()));
        }
    }
    if action == "merge" {
        return target_file(request.get("output").ok_or("Ziel fehlt")?, &["pdf"]);
    }
    let format = request.get("format").and_then(Value::as_str).unwrap_or("docx");
    if !["docx", "rtf", "odt"].contains(&format) {
        return Err(format!("Format nicht erlaubt: {format}"));
    }
    if let Some(output) = request.get("output").filter(|v| !v.is_null()) {
        target_file(output, &[format])?;
    }
    if let Some(folder) = request.get("outputDir").filter(|v| !v.is_null()) {
        if !local_path(folder, "Ordner")?.is_dir() {
            return Err("Ordner nicht gefunden".into());
        }
    }
    if let Some(template) = request.get("template").filter(|v| !v.is_null()) {
        let path = local_path(template, "Vorlage")?;
        if !["docx", "dotx"].contains(&extension(&path).as_str()) || !path.is_file() {
            return Err("Vorlage nicht erlaubt".into());
        }
    }
    Ok(())
}

/// Der laufende Auftrag, damit die Oberfläche ihn abbrechen kann.
#[derive(Default)]
struct Job {
    child: Arc<Mutex<Option<Child>>>,
    cancelled: AtomicBool,
}

static TEMP_COUNTER: AtomicU64 = AtomicU64::new(0);

fn engine_path(app: &AppHandle) -> Result<PathBuf, String> {
    let exe = if cfg!(windows) { "cnvrtr_core.exe" } else { "cnvrtr_core" };
    Ok(app.path().resource_dir().map_err(|e| e.to_string())?.join("payload").join("cnvrtr_core").join(exe))
}

/// Startet die Engine. Der Auftrag geht über stdin und taucht so nicht in der Prozessliste auf.
fn run_engine(app: &AppHandle, job: Option<&Job>, request: &Value) -> Result<Value, String> {
    let path = engine_path(app)?;
    let mut command = Command::new(&path);
    command.arg("--request").stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
    if let Ok(dir) = app.path().app_data_dir() {
        command.env("CNVRTR_DATA_DIR", dir);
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

    drop(stdin);
    let shared = job.map(|job| {
        job.cancelled.store(false, Ordering::SeqCst);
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

/// Prüft einen Code „CNV1.<Nutzlast>.<Signatur>“ und liefert den Namen des Unterstützers.
fn verify_supporter(code: &str) -> Option<String> {
    let key: [u8; 32] = base64::engine::general_purpose::STANDARD.decode(SUPPORTER_KEY).ok()?.try_into().ok()?;
    verify_with(&key, code)
}

fn verify_with(key: &[u8; 32], code: &str) -> Option<String> {
    use ed25519_dalek::{Signature, VerifyingKey};
    let b64 = base64::engine::general_purpose::URL_SAFE_NO_PAD;
    let mut parts = code.trim().split('.');
    let (Some("CNV1"), Some(payload), Some(sig), None) = (parts.next(), parts.next(), parts.next(), parts.next()) else {
        return None;
    };
    // Wie in der Mac-App: Standard- und URL-Alphabet, mit oder ohne Auffüllung
    let decode = |part: &str| b64.decode(part.trim_end_matches('=').replace('+', "-").replace('/', "_")).ok();
    let payload = decode(payload)?;
    let sig = Signature::from_slice(&decode(sig)?).ok()?;
    VerifyingKey::from_bytes(key).ok()?.verify_strict(&payload, &sig).ok()?;
    let text = String::from_utf8(payload).ok()?;
    Some(text.split('|').next().unwrap_or(&text).to_string())
}

fn supporter_file(app: &AppHandle) -> Option<PathBuf> {
    Some(app.path().app_data_dir().ok()?.join("supporter-code"))
}

fn stored_supporter(app: &AppHandle) -> Option<String> {
    verify_supporter(&std::fs::read_to_string(supporter_file(app)?).ok()?)
}

/// Erlaubt das Beenden ohne erneuten Hinweis.
#[derive(Default)]
struct QuitGate(AtomicBool);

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
    check_request(&request, false)?;
    tauri::async_runtime::spawn_blocking(move || {
        let job = app.state::<Job>();
        let result = run_engine(&app, Some(job.inner()), &request)?;
        if let Some(paths) = result.get("outputs").and_then(Value::as_array) {
            let state = app.state::<Outputs>();
            let mut known = state.0.lock().unwrap();
            known.extend(paths.iter().filter_map(Value::as_str).map(PathBuf::from));
        }
        Ok(result)
    })
    .await
    .map_err(|e| e.to_string())?
}

/// Sprachpakete: unabhängig vom laufenden Umwandlungsauftrag.
#[tauri::command]
async fn engine_side(app: AppHandle, request: Value) -> Result<Value, String> {
    check_request(&request, true)?;
    tauri::async_runtime::spawn_blocking(move || run_engine(&app, None, &request))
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
fn supporter(app: AppHandle) -> Option<String> {
    stored_supporter(&app)
}

#[tauri::command]
fn activate_supporter(app: AppHandle, code: String) -> Result<String, String> {
    let name = verify_supporter(&code).ok_or("invalid")?;
    let path = supporter_file(&app).ok_or("Kein Datenordner")?;
    std::fs::create_dir_all(path.parent().unwrap()).map_err(|e| e.to_string())?;
    std::fs::write(path, code.trim()).map_err(|e| e.to_string())?;
    Ok(name)
}

#[tauri::command]
fn open_link(app: AppHandle, name: String) -> Result<(), String> {
    let (_, url) = LINKS.iter().find(|(key, _)| *key == name).ok_or("Unbekannter Link")?;
    app.opener().open_url(*url, None::<&str>).map_err(|e| e.to_string())
}

#[tauri::command]
fn quit_app(app: AppHandle) {
    app.state::<QuitGate>().0.store(true, Ordering::SeqCst);
    app.exit(0);
}

/// Lizenztext aus der Datei LICENSE im Projekt, beim Bauen eingebettet.
#[tauri::command]
fn license_text() -> &'static str {
    include_str!("../../LICENSE")
}

/// Namen der installierten Schriftfamilien für die Auswahl in den Einstellungen.
/// Gibt nur Namen zurück, keine Pfade; die DOCX speichert ebenfalls nur den Namen.
#[tauri::command]
async fn system_fonts() -> Result<Vec<String>, String> {
    tauri::async_runtime::spawn_blocking(installed_fonts)
        .await
        .map_err(|error| error.to_string())
}

fn installed_fonts() -> Vec<String> {
    {
        let mut db = fontdb::Database::new();
        db.load_system_fonts();
        let mut names: Vec<String> = db
            .faces()
            .filter_map(|face| {
                face.families
                    .iter()
                    .find(|(_, lang)| *lang == fontdb::Language::English_UnitedStates)
                    .or_else(|| face.families.first())
                    .map(|(name, _)| name.trim().to_string())
            })
            // Mit Punkt beginnende Namen sind interne Systemschriften (macOS)
            .filter(|name| !name.is_empty() && !name.starts_with('.') && name.len() <= 100)
            .collect();
        names.sort_by_key(|name| name.to_lowercase());
        names.dedup_by(|a, b| a.eq_ignore_ascii_case(b));
        names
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
    if data.len() > MAX_TEMP_BYTES {
        return Err("Bild zu groß".into());
    }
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

/// Nur Dokumente, die die Engine in diesem Lauf erzeugt hat.
fn known_document(app: &AppHandle, path: &str) -> Result<PathBuf, String> {
    let path = PathBuf::from(path);
    let known = app.state::<Outputs>().0.lock().unwrap().contains(&path);
    if !known || !DOCUMENT_TYPES.contains(&extension(&path).as_str()) {
        return Err("Datei nicht erlaubt".into());
    }
    Ok(path)
}

#[tauri::command]
fn open_document(app: AppHandle, path: String) -> Result<(), String> {
    // Startet das zugehörige Programm: nur eigene Ergebnisse, nie etwas Ausführbares.
    let path = known_document(&app, &path)?;
    app.opener().open_path(path.to_string_lossy(), None::<&str>).map_err(|e| e.to_string())
}

#[tauri::command]
fn reveal_document(app: AppHandle, path: String) -> Result<(), String> {
    let path = known_document(&app, &path)?;
    app.opener().reveal_item_in_dir(path).map_err(|e| e.to_string())
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .manage(Job::default())
        .manage(QuitGate::default())
        .manage(Outputs::default())
        .invoke_handler(tauri::generate_handler![
            system_fonts,
            engine, engine_side, cancel, supporter, activate_supporter, open_link, quit_app, license_text,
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
                    let result = run_engine(&handle, None, &request);
                    println!("{result:?}");
                    handle.exit(if result.is_ok() { 0 } else { 1 });
                });
            }
            Ok(())
        })
        .on_window_event(|window, event| {
            // Fenster schließen beendet die App: vorher der Spendenhinweis, außer für Unterstützer.
            if let tauri::WindowEvent::CloseRequested { api, .. } = event {
                let app = window.app_handle();
                if !app.state::<QuitGate>().0.load(Ordering::SeqCst) && stored_supporter(app).is_none() {
                    api.prevent_close();
                    let _ = window.emit("quit-requested", ());
                }
            }
        })
        .build(tauri::generate_context!())
        .expect("App-Start fehlgeschlagen")
        .run(|app, event| {
            // Cmd+Q bzw. Beenden aus dem Menü
            if let RunEvent::ExitRequested { code: None, api, .. } = event {
                if !app.state::<QuitGate>().0.load(Ordering::SeqCst) && stored_supporter(app).is_none() {
                    api.prevent_exit();
                    let _ = app.emit("quit-requested", ());
                }
            }
        });
}

#[cfg(test)]
mod tests {
    use super::*;
    use ed25519_dalek::{Signer, SigningKey};

    fn make(key: &SigningKey, payload: &str) -> String {
        let b64 = base64::engine::general_purpose::URL_SAFE_NO_PAD;
        let sig = key.sign(payload.as_bytes());
        format!("CNV1.{}.{}", b64.encode(payload), b64.encode(sig.to_bytes()))
    }

    #[test]
    fn supporter_codes() {
        let signing = SigningKey::from_bytes(&[7; 32]);
        let public = signing.verifying_key().to_bytes();
        let code = make(&signing, "Erika Muster|2026-11-07");
        assert_eq!(verify_with(&public, &code).as_deref(), Some("Erika Muster"));
        assert_eq!(verify_with(&public, &format!("  {code}\n")).as_deref(), Some("Erika Muster"));
        let standard = code.replace('-', "+").replace('_', "/") + "==";
        assert!(verify_with(&public, &standard).is_some() || !code.contains(['-', '_']));
        let forged = code.replacen("CNV1.", "CNV1.X", 1);
        assert!(verify_with(&public, &forged).is_none());
        let other = SigningKey::from_bytes(&[8; 32]);
        assert!(verify_with(&public, &make(&other, "Erika Muster")).is_none());
        assert!(verify_with(&public, "CNV2.a.b").is_none());
        assert!(verify_with(&public, &(code.clone() + ".x")).is_none());
        assert!(verify_with(&public, "").is_none());
        assert!(verify_supporter(&code).is_none(), "Testschlüssel darf nicht als echter gelten");
    }

    #[test]
    fn system_fonts_are_listed() {
        let names = installed_fonts();
        assert!(!names.is_empty(), "keine Schriften gefunden");
        assert!(names.iter().all(|n| !n.starts_with('.')));
        assert!(names.windows(2).all(|w| w[0].to_lowercase() <= w[1].to_lowercase()));
    }

    #[test]
    fn requests_are_checked() {
        let dir = std::env::temp_dir().join(format!("cnvrtr-test-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let pdf = dir.join("in.pdf");
        std::fs::write(&pdf, b"%PDF").unwrap();
        let input = pdf.to_str().unwrap();
        let out = |name: &str| dir.join(name).to_str().unwrap().to_string();
        let ok = |r: Value, side: bool| check_request(&r, side).is_ok();

        assert!(ok(json!({"inputs": [input], "output": out("a.docx")}), false));
        assert!(ok(json!({"inputs": [input], "outputDir": dir.to_str().unwrap(), "format": "odt"}), false));
        assert!(ok(json!({"action": "merge", "inputs": [input], "output": out("m.pdf")}), false));
        assert!(ok(json!({"action": "languages"}), true));
        // Falsche Endung, fremde Aktion, relative Pfade, „..“, Netzwerkpfad, fehlende Eingabe
        assert!(!ok(json!({"inputs": [input], "output": out(".bashrc")}), false));
        assert!(!ok(json!({"inputs": [input], "output": out("a.rtf"), "format": "docx"}), false));
        assert!(!ok(json!({"action": "merge", "inputs": [input], "output": out("m.docx")}), false));
        assert!(!ok(json!({"action": "download_language"}), false));
        assert!(!ok(json!({"action": "merge", "inputs": [input], "output": out("m.pdf")}), true));
        assert!(!ok(json!({"inputs": ["in.pdf"], "output": out("a.docx")}), false));
        assert!(!ok(json!({"inputs": [input], "output": format!("{}/../a.docx", dir.display())}), false));
        assert!(!ok(json!({"inputs": [input], "output": "//server/share/a.docx"}), false));
        assert!(!ok(json!({"inputs": [out("fehlt.pdf")], "output": out("a.docx")}), false));
        assert!(!ok(json!({"inputs": [input], "template": input}), false));
        std::fs::remove_dir_all(&dir).unwrap();
    }
}
