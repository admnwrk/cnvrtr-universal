#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use serde_json::Value;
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
const LINKS: [(&str, &str); 5] = [
    ("donate", "https://adminwerk.com/en/programme/cnvrtr/#unterstuetzen"),
    ("website", "https://adminwerk.com/en/programme/cnvrtr/"),
    ("source", "https://github.com/admnwrk/cnvrtr-universal"),
    ("email", "mailto:post@adminwerk.com"),
    ("lost", "https://adminwerk.com/en/lizenz/"),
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

/// Produktkennung (gleich in der Mac-App) und Sperrliste nach Spezifikation 1.1.
const PROGRAM: &str = "cnvrtr";
const BLOCKED: &[&str] = &[];

/// Geprüfter Code. `kind` leer = Spende; `mail_hash` = Feld 7 (Mail-Bindung) oder None.
#[derive(Clone, Debug, PartialEq, Eq)]
struct License {
    name: String,
    kind: String,
    program: String,
    seats: u32,
    order: String,
    mail_hash: Option<String>,
}

/// hex(SHA-256(lower(trim(Mail)) + "|" + Bestellnummer))
fn mail_hash(mail: &str, order: &str) -> String {
    use sha2::{Digest, Sha256};
    let d = Sha256::digest(format!("{}|{}", mail.trim().to_lowercase(), order).as_bytes());
    d.iter().map(|b| format!("{b:02x}")).collect()
}

fn mail_matches(l: &License, mail: &str) -> bool {
    l.mail_hash.as_ref().is_none_or(|h| mail_hash(mail, &l.order) == *h)
}

/// Prüft einen Code „CNV1.<Nutzlast>.<Signatur>“ mit dem echten Schlüssel.
fn verify_supporter(code: &str) -> Result<License, String> {
    let key: [u8; 32] = base64::engine::general_purpose::STANDARD
        .decode(SUPPORTER_KEY).ok().and_then(|k| k.try_into().ok()).ok_or("invalid")?;
    verify_with(&key, code, PROGRAM, BLOCKED)
}

/// Fehler: "invalid" oder "program:<kennung>".
fn verify_with(key: &[u8; 32], code: &str, program: &str, blocked: &[&str]) -> Result<License, String> {
    use ed25519_dalek::{Signature, VerifyingKey};
    let b64 = base64::engine::general_purpose::URL_SAFE_NO_PAD;
    let invalid = || "invalid".to_string();
    let mut parts = code.trim().split('.');
    let (Some("CNV1"), Some(payload), Some(sig), None) = (parts.next(), parts.next(), parts.next(), parts.next()) else {
        return Err(invalid());
    };
    // Wie in der Mac-App: Standard- und URL-Alphabet, mit oder ohne Auffüllung
    let decode = |part: &str| b64.decode(part.trim_end_matches('=').replace('+', "-").replace('/', "_")).ok();
    let payload = decode(payload).ok_or_else(invalid)?;
    let sig = Signature::from_slice(&decode(sig).ok_or_else(invalid)?).map_err(|_| invalid())?;
    VerifyingKey::from_bytes(key).and_then(|k| k.verify_strict(&payload, &sig)).map_err(|_| invalid())?;
    let text = String::from_utf8(payload).map_err(|_| invalid())?;
    let f: Vec<&str> = text.split('|').collect();
    let name = f[0].to_string();
    let hex = |s: &str| s.len() == 64 && s.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b));
    let licensed = f.len() == 6 || (f.len() == 7 && hex(f[6]));
    if licensed && ["private", "company", "enterprise"].contains(&f[2]) {
        if let Ok(seats) = f[4].parse::<u32>() {
            if blocked.contains(&f[5]) {
                return Err(invalid());
            }
            if f[3] != program && f[3] != "*" {
                return Err(format!("program:{}", f[3]));
            }
            return Ok(License { name, kind: f[2].into(), program: f[3].into(), seats, order: f[5].into(),
                                mail_hash: f.get(6).map(|h| h.to_string()) });
        }
    }
    // Spende (2 Felder) und alles Unbekannte mit gültiger Signatur
    Ok(License { name, kind: String::new(), program: String::new(), seats: 0, order: String::new(), mail_hash: None })
}

fn data_file(app: &AppHandle, name: &str) -> Option<PathBuf> {
    Some(app.path().app_data_dir().ok()?.join(name))
}

#[cfg_attr(not(feature = "deploy"), allow(dead_code))]
/// Rechnerweiter Ordner für eine vom Administrator installierte Lizenz (fest, nie aus Eingaben).
fn machine_dir() -> Option<PathBuf> {
    #[cfg(windows)]
    { std::env::var_os("ProgramData").map(|d| PathBuf::from(d).join("Cnvrtr")) }
    #[cfg(target_os = "macos")]
    { Some(PathBuf::from("/Library/Application Support/Cnvrtr")) }
    #[cfg(all(unix, not(target_os = "macos")))]
    { Some(PathBuf::from("/etc/cnvrtr")) }
}

/// Datei „license“: erste Zeile Mail, zweite Zeile Code.
#[cfg_attr(not(feature = "deploy"), allow(dead_code))]
const MACHINE_FILE: &str = "license";
const MAX_INPUT: usize = 4096;

/// Prüft Code und Mail; Fehler: "invalid", "mail", "program:<kennung>".
fn check_pair(code: &str, mail: &str) -> Result<License, String> {
    if code.len() > MAX_INPUT || mail.len() > 320 {
        return Err("invalid".into());
    }
    let l = verify_supporter(code)?;
    if !mail_matches(&l, mail) {
        return Err("mail".into());
    }
    Ok(l)
}

/// Schreibt atomar: neue Nachbardatei mit Zufallsnamen (create_new folgt keinem vorhandenen Link und
/// schlägt fehl, wenn der Name schon existiert), dann ersetzen. `mode` gilt unter Unix.
fn write_atomic(dir: &Path, name: &str, text: &str, mode: u32) -> std::io::Result<()> {
    std::fs::create_dir_all(dir)?;
    let nonce: u64 = {
        use std::hash::{BuildHasher, Hasher};
        let mut h = std::collections::hash_map::RandomState::new().build_hasher();
        h.write_u128(std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_nanos()).unwrap_or(0));
        h.finish()
    };
    let tmp = dir.join(format!(".{name}.{nonce:016x}.new"));
    let mut options = std::fs::OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(mode).custom_flags(libc_nofollow());
    }
    #[cfg(not(unix))]
    let _ = mode;
    let result = options.open(&tmp).and_then(|mut f| {
        f.write_all(text.as_bytes())?;
        f.sync_all()
    });
    if let Err(e) = result {
        let _ = std::fs::remove_file(&tmp);
        return Err(e);
    }
    std::fs::rename(&tmp, dir.join(name)).inspect_err(|_| { let _ = std::fs::remove_file(&tmp); })
}

/// O_NOFOLLOW ohne libc-Abhängigkeit (Werte aus den Systemheadern).
#[cfg(unix)]
fn libc_nofollow() -> i32 {
    if cfg!(target_os = "macos") { 0x0100 } else { 0o400000 }
}

/// Rechnerweiter Ordner: darf nie ein Link sein. Unter Windows dürfen normale Benutzer in
/// %ProgramData% Ordner anlegen; ein vorab angelegter oder umgebogener Ordner wird darum
/// entfernt, neu angelegt und auf Administratoren/SYSTEM (Vollzugriff) und Benutzer (Lesen) beschränkt.
#[cfg(feature = "deploy")]
fn prepare_machine_dir(dir: &Path) -> std::io::Result<()> {
    use std::io::{Error, ErrorKind};
    #[cfg(windows)]
    {
        if let Ok(meta) = std::fs::symlink_metadata(dir) {
            if meta.file_type().is_symlink() || !meta.is_dir() {
                std::fs::remove_dir(dir).or_else(|_| std::fs::remove_file(dir))?;
            } else {
                std::fs::remove_dir_all(dir)?;
            }
        }
        std::fs::create_dir(dir)?; // schlägt fehl, falls jemand den Ordner inzwischen wieder angelegt hat
        let system_root = std::env::var_os("SystemRoot").map(PathBuf::from).unwrap_or_else(|| PathBuf::from(r"C:\Windows"));
        let icacls = system_root.join("System32").join("icacls.exe");
        let status = Command::new(icacls)
            .arg(dir)
            .args(["/inheritance:r", "/grant:r", "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F", "*S-1-5-32-545:(OI)(CI)RX"])
            .stdout(Stdio::null()).stderr(Stdio::null()).status()?;
        if !status.success() {
            return Err(Error::new(ErrorKind::PermissionDenied, "Rechte für den Lizenzordner ließen sich nicht setzen"));
        }
    }
    #[cfg(unix)]
    {
        if let Ok(meta) = std::fs::symlink_metadata(dir) {
            if meta.file_type().is_symlink() || !meta.is_dir() {
                return Err(Error::new(ErrorKind::InvalidInput, "Lizenzordner ist kein echter Ordner"));
            }
        } else {
            std::fs::create_dir_all(dir)?;
            use std::os::unix::fs::PermissionsExt;
            std::fs::set_permissions(dir, std::fs::Permissions::from_mode(0o755))?;
        }
    }
    let meta = std::fs::symlink_metadata(dir)?;
    if meta.file_type().is_symlink() || !meta.is_dir() {
        return Err(Error::new(ErrorKind::InvalidInput, "Lizenzordner ist kein echter Ordner"));
    }
    Ok(())
}

#[cfg_attr(not(feature = "deploy"), allow(dead_code))]
/// Rechnerweit nur Company und Unlimited: eine Single License gilt für eine Person, eine Spende für niemanden.
/// Außerdem nur Codes mit Mail-Bindung (Feld 7): ältere Codes ohne sie gelten mit jeder Adresse.
fn machine_allowed(l: &License) -> bool {
    matches!(l.kind.as_str(), "company" | "enterprise") && l.mail_hash.is_some()
}

#[cfg(not(feature = "deploy"))]
fn machine_license() -> Option<(License, String, String)> {
    None
}

#[cfg(feature = "deploy")]
fn machine_license() -> Option<(License, String, String)> {
    let text = std::fs::read_to_string(machine_dir()?.join(MACHINE_FILE)).ok()?;
    if text.len() > MAX_INPUT * 2 {
        return None;
    }
    let mut lines = text.lines();
    let mail = lines.next()?.trim().to_string();
    let code = lines.next()?.trim().to_string();
    let l = check_pair(&code, &mail).ok()?;
    machine_allowed(&l).then_some((l, code, mail))
}

/// Gespeicherter Code mit Mail, beim Start erneut geprüft (passt die Mail nicht, gilt er als nicht eingetragen).
/// Eine eigene Eingabe des Benutzers hat Vorrang vor der rechnerweiten Lizenz.
fn stored_supporter(app: &AppHandle) -> Option<(License, String, String)> {
    user_license(app).or_else(machine_license)
}

fn user_license(app: &AppHandle) -> Option<(License, String, String)> {
    let code = std::fs::read_to_string(data_file(app, "supporter-code")?).ok()?;
    let mail = data_file(app, "supporter-mail").and_then(|p| std::fs::read_to_string(p).ok()).unwrap_or_default();
    let l = verify_supporter(&code).ok()?;
    mail_matches(&l, &mail).then(|| (l, code.trim().to_string(), mail.trim().to_string()))
}

/// Kommandozeile für Administratoren, ohne Fenster:
///   --install-license --email <mail> --code <code>   rechnerweit eintragen (Exit 0)
///   --remove-license                                 rechnerweite Lizenz entfernen
/// Exit-Codes: 0 ok, 2 Aufruf falsch, 3 Code ungültig, 4 Mail passt nicht, 5 anderes Programm, 6 Schreibfehler,
/// 7 Lizenz gilt für eine Person (Single License oder Spende).
#[cfg(not(feature = "deploy"))]
fn license_cli(_args: &[String]) -> Option<i32> {
    None
}

#[cfg(feature = "deploy")]
fn license_cli(args: &[String]) -> Option<i32> {
    match args.first().map(String::as_str) {
        Some("--install-license") => {}
        Some("--remove-license") if args.len() == 1 => {
            let Some(dir) = machine_dir() else { return Some(6) };
            return Some(match std::fs::remove_file(dir.join(MACHINE_FILE)) {
                Ok(()) => { println!("Lizenz entfernt."); 0 }
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => 0,
                Err(e) => { eprintln!("Entfernen fehlgeschlagen: {e}"); 6 }
            });
        }
        Some("--remove-license") => return Some(2),
        _ => return None,
    }
    // Werte auch aus Umgebung oder Datei, damit der Code nicht in Prozessliste und Logs steht.
    let (mut mail, mut code) = (None, None);
    let mut rest = args[1..].iter();
    while let Some(flag) = rest.next() {
        if flag == "--from-env" {
            if mail.is_some() || code.is_some() { return Some(2) }
            mail = std::env::var("CNVRTR_LICENSE_EMAIL").ok().map(|v| v.trim().to_string());
            code = std::env::var("CNVRTR_LICENSE_CODE").ok().map(|v| v.trim().to_string());
            continue;
        }
        let slot = match flag.as_str() { "--email" => &mut mail, "--code" | "--code-file" => &mut code, _ => return Some(2) };
        let Some(v) = rest.next() else { return Some(2) };
        if slot.is_some() { return Some(2) }
        if flag == "--code-file" {
            match std::fs::File::open(v).and_then(|f| { let mut t = String::new(); f.take(MAX_INPUT as u64 + 1).read_to_string(&mut t).map(|_| t) }) {
                Ok(t) => *slot = Some(t.trim().to_string()),
                Err(e) => { eprintln!("Code-Datei nicht lesbar: {e}"); return Some(2) }
            }
        } else {
            *slot = Some(v.trim().to_string());
        }
    }
    let (Some(mail), Some(code)) = (mail, code) else {
        eprintln!("Aufruf: --install-license --email <mail> --code <code>");
        return Some(2);
    };
    let l = match check_pair(&code, &mail) {
        Ok(l) => l,
        Err(e) if e == "mail" => { eprintln!("Die E-Mail-Adresse passt nicht zum Code."); return Some(4) }
        Err(e) if e.starts_with("program:") => { eprintln!("Der Code gilt für ein anderes Programm."); return Some(5) }
        Err(_) => { eprintln!("Der Code ist ungültig."); return Some(3) }
    };
    if !machine_allowed(&l) {
        eprintln!("Rechnerweit gehen nur Company- und Unlimited-Lizenzen mit Mail-Bindung.");
        return Some(7);
    }
    let Some(dir) = machine_dir() else { return Some(6) };
    if let Err(e) = prepare_machine_dir(&dir).and_then(|()| write_atomic(&dir, MACHINE_FILE, &format!("{mail}\n{code}\n"), 0o644)) {
        eprintln!("Schreiben nach {} fehlgeschlagen (Administratorrechte?): {e}", dir.display());
        return Some(6);
    }
    println!("Lizenz installiert: {} ({}, {} Plätze, Bestellung {})", l.name, l.kind, l.seats, l.order);
    Some(0)
}

fn supporter_out((l, code, mail): (License, String, String)) -> Value {
    serde_json::json!({"name": l.name, "kind": l.kind, "program": l.program, "seats": l.seats, "order": l.order,
                       "code": code, "mail": mail, "managed": false})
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
fn supporter(app: AppHandle) -> Option<Value> {
    if let Some(l) = user_license(&app) {
        return Some(supporter_out(l));
    }
    machine_license().map(|l| {
        let mut v = supporter_out(l);
        v["managed"] = Value::Bool(true);
        v
    })
}

/// Prüft Code und Mail und speichert beides. Fehler: "invalid", "mail", "program:<kennung>".
#[tauri::command]
fn activate_supporter(app: AppHandle, code: String, mail: String) -> Result<Value, String> {
    let l = check_pair(&code, &mail)?;
    let dir = app.path().app_data_dir().map_err(|e| e.to_string())?;
    // Ungültige Codes kommen nie bis hier
    for (name, text) in [("supporter-mail", mail.trim()), ("supporter-code", code.trim())] {
        write_atomic(&dir, name, text, 0o600).map_err(|e| e.to_string())?;
    }
    Ok(supporter_out((l, code.trim().to_string(), mail.trim().to_string())))
}

#[tauri::command]
fn remove_supporter(app: AppHandle) {
    for name in ["supporter-code", "supporter-mail"] {
        if let Some(p) = data_file(&app, name) {
            let _ = std::fs::remove_file(p);
        }
    }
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
    let args: Vec<String> = std::env::args().skip(1).collect();
    if let Some(code) = license_cli(&args) {
        std::process::exit(code);
    }
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .manage(Job::default())
        .manage(QuitGate::default())
        .manage(Outputs::default())
        .invoke_handler(tauri::generate_handler![
            system_fonts,
            engine, engine_side, cancel, supporter, activate_supporter, remove_supporter, open_link, quit_app, license_text,
            temp_path, write_temp_png, remove_temp, open_document, reveal_document
        ])
        .setup(|app| {
            // Reste eines abgestürzten Laufs: Zwischendateien können Dokumentinhalte enthalten.
            if let Ok(dir) = temp_dir(app.handle()) {
                let _ = std::fs::remove_dir_all(&dir);
            }
            // Selbsttest ohne Klicks: CNVRTR_SMOKE="eingabe|ausgabe". Nur mit Feature „smoke“,
            // weil er die Prüfung der Aufträge umgeht.
            #[cfg(feature = "smoke")]
            if let Ok(spec) = std::env::var("CNVRTR_SMOKE") {
                let handle = app.handle().clone();
                std::thread::spawn(move || {
                    let (input, output) = spec.split_once('|').expect("eingabe|ausgabe");
                    let request = serde_json::json!({"inputs": [input], "output": output, "format": output.rsplit('.').next()});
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


    const TEST_KEY: &str = "ebVWLo/mVPlAeLES6KmLp5AfhTrmlb7X4OORC60ElmQ=";
    const V1: &str = "CNV1.RXJpa2EgTXVzdGVyfDIwMjYtMTItMDI.02yjmcUQUf00qv-dNugCdaARaZJVEXMiZczA6Qli0pK38fa74epPGky5tFhNDxNE3ZiWU0EQOtJliHtkqhuSDw";
    const V2: &str = "CNV1.RXJpa2EgTXVzdGVyfDIwMjYtMTItMDJ8cHJpdmF0ZXxjbnZydHJ8MXxBVy0yMDI2MTIwMi1LN1FNMlhQQQ.MJMmiTd78uNzN3xQErxkNYSFV-vMvbdYDIzxAd3kh4oiuP5t-HZreQWxBQzkWZyl0ElFjIAf71yICIA88DQbBQ";
    const V3: &str = "CNV1.TXVzdGVyIEdtYkh8MjAyNi0xMi0wMnxjb21wYW55fHNjcmx5fDIwfEFXLTIwMjYxMjAyLUIzSE44UlRF.NyTqkQt_nRe9zrIOhuOlzdc9wbfSW5_HLYH5OMJvwYzeCXEmwujZtLoM7EwK9NzaQEFQf3GtmcPbWBBmih45CA";
    const V4: &str = "CNV1.QmVpc3BpZWwgQUd8MjAyNi0xMi0wMnxlbnRlcnByaXNlfCp8MHxBVy0yMDI2MTIwMi1aOVdYNENERg.SCYl-ejChI1UQfYyWq9J6eIXeZs3adaIzVOtzPN1_DhVLeNTHUpq7U3n7KnRMDo-1B3DjRTFdc0DM-9Y2EvsBA";
    const V10: &str = "CNV1.RXJpa2EgTXVzdGVyfDIwMjYtMTItMDd8cHJpdmF0ZXxzY3JseXwxfEFXLTIwMjYxMjA3LU00SUxUM1NUfDQzOTFlZjE5YWY4MmNhN2YwZGIzM2U2YzRhMjk5MDExNzJiY2Q4ZTdlODE2NzAxNzI5N2E4MjFlNDA5NTFjMDM.lBG0hN_15Ko_n0099lkO9IT5sSuosGndBpb5_4WQEKNMaRQByv8Ndk5x4JnAgb-iYbbJCZGOQjGCUW9A59zSCw";
    const V11: &str = "CNV1.TXVzdGVyIEdtYkh8MjAyNi0xMi0wN3xjb21wYW55fGNudnJ0cnw1fEFXLTIwMjYxMjA3LU01SUxUM1NUfDYxMDMyOWNhMmJmMDYyMDdjZDUyY2YzM2MwNzVmM2U2Y2E4MTlhMmY2MjI5NjFkZDI1ZTA0MGQxNDgwZDdmOGE.lgStLTvHwepMKffROb2MNJ67SI4CdA6VEtJ8bLTT6xSLuv5Xg0v7kudjpQ0rHo3EKhTUfLAesfgZu2awbNkQDQ";

    fn key() -> [u8; 32] {
        base64::engine::general_purpose::STANDARD.decode(TEST_KEY).unwrap().try_into().unwrap()
    }
    fn check(code: &str) -> Result<License, String> {
        verify_with(&key(), code, "cnvrtr", &[])
    }

    #[test]
    fn atomic_write_refuses_existing_link() {
        let dir = std::env::temp_dir().join(format!("cnvrtr-atomic-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        write_atomic(&dir, "license", "a\nb\n", 0o600).unwrap();
        assert_eq!(std::fs::read_to_string(dir.join("license")).unwrap(), "a\nb\n");
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            assert_eq!(std::fs::metadata(dir.join("license")).unwrap().permissions().mode() & 0o777, 0o600);
            // Ein vorab gesetzter Link auf „license“ wird ersetzt, nicht beschrieben.
            let victim = dir.join("victim");
            std::fs::write(&victim, "unverändert").unwrap();
            std::fs::remove_file(dir.join("license")).unwrap();
            std::os::unix::fs::symlink(&victim, dir.join("license")).unwrap();
            write_atomic(&dir, "license", "neu", 0o600).unwrap();
            assert_eq!(std::fs::read_to_string(&victim).unwrap(), "unverändert");
        }
        let leftovers = std::fs::read_dir(&dir).unwrap().filter(|e| e.as_ref().unwrap().file_name().to_string_lossy().ends_with(".new")).count();
        assert_eq!(leftovers, 0);
        std::fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn machine_only_company_and_unlimited() {
        assert!(!machine_allowed(&check(V1).unwrap()), "Spende");
        assert!(!machine_allowed(&check(V2).unwrap()), "Single License");
        assert!(machine_allowed(&check(V11).unwrap()), "Company License");
        assert!(!machine_allowed(&check(V4).unwrap()), "Unlimited ohne Mail-Bindung (alter Code)");
    }

    #[cfg(not(feature = "deploy"))]
    #[test]
    fn public_build_has_no_license_switches() {
        assert_eq!(license_cli(&["--install-license".into()]), None);
        assert!(machine_license().is_none());
    }

    #[cfg(feature = "deploy")]
    #[test]
    fn license_cli_arguments() {
        let a = |v: &[&str]| license_cli(&v.iter().map(|s| s.to_string()).collect::<Vec<_>>());
        assert_eq!(a(&[]), None, "ohne Lizenzbefehl startet die App normal");
        assert_eq!(a(&["datei.pdf"]), None);
        assert_eq!(a(&["--install-license"]), Some(2));
        assert_eq!(a(&["--install-license", "--email", "a@b.c"]), Some(2));
        assert_eq!(a(&["--install-license", "--email", "a@b.c", "--email", "x@y.z", "--code", "C"]), Some(2));
        assert_eq!(a(&["--install-license", "--email", "a@b.c", "--code", "C", "--seats", "9"]), Some(2));
        assert_eq!(a(&["--install-license", "--email", "a@b.c", "--code"]), Some(2));
        assert_eq!(a(&["--install-license", "--email", "a@b.c", "--code", "CNV1.x.y"]), Some(3));
        assert_eq!(a(&["--install-license", "--email", "a@b.c", "--code", &"A".repeat(5000)]), Some(3));
        assert_eq!(a(&["--remove-license", "--force"]), Some(2));
        assert_eq!(a(&["--install-license", "--email", "a@b.c", "--code-file", "/nicht/vorhanden"]), Some(2));
        assert_eq!(a(&["--install-license", "--from-env", "--email", "a@b.c"]), Some(2), "Quelle doppelt");
        let file = std::env::temp_dir().join(format!("cnvrtr-code-{}", std::process::id()));
        std::fs::write(&file, "CNV1.x.y\n").unwrap();
        assert_eq!(a(&["--install-license", "--email", "a@b.c", "--code-file", file.to_str().unwrap()]), Some(3));
        let _ = std::fs::remove_file(file);
    }

    #[test]
    fn spec_vectors() {
        assert_eq!(check(V1).unwrap().name, "Erika Muster");
        assert!(check(V1).unwrap().kind.is_empty());
        assert_eq!(check(V2).unwrap().kind, "private");
        assert_eq!(check(V3), Err("program:scrly".into()));
        assert_eq!(check(V4).unwrap().seats, 0);
        assert!(check(&format!("\n {V2} \n")).is_ok());
        assert!(check(&(V2.replace('-', "+").replace('_', "/") + "==")).is_ok());
        assert_eq!(check(&V2.replacen("CNV1", "CNV2", 1)), Err("invalid".into()));
        assert_eq!(verify_with(&key(), V2, "cnvrtr", &["AW-20261202-K7QM2XPA"]), Err("invalid".into()));
        assert!(verify_supporter(V1).is_err(), "Testschlüssel darf nicht als echter gelten");
    }

    #[test]
    fn mail_binding() {
        assert_eq!(mail_hash("chris@adminwerk.com", "AW-20261207-M4ILT3ST"), "4391ef19af82ca7f0db33e6c4a29901172bcd8e7e8167017297a821e40951c03");
        assert_eq!(check(V10), Err("program:scrly".into()));
        let l = check(V11).unwrap();
        assert_eq!((l.kind.as_str(), l.seats), ("company", 5));
        assert!(mail_matches(&l, " Chris@AdminWerk.com\n"));
        assert!(!mail_matches(&l, "chris@adminwerk.systems") && !mail_matches(&l, ""));
        assert!(mail_matches(&check(V2).unwrap(), ""), "alte Lizenz ohne Mail");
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

        assert!(ok(serde_json::json!({"inputs": [input], "output": out("a.docx")}), false));
        assert!(ok(serde_json::json!({"inputs": [input], "outputDir": dir.to_str().unwrap(), "format": "odt"}), false));
        assert!(ok(serde_json::json!({"action": "merge", "inputs": [input], "output": out("m.pdf")}), false));
        assert!(ok(serde_json::json!({"action": "languages"}), true));
        // Falsche Endung, fremde Aktion, relative Pfade, „..“, Netzwerkpfad, fehlende Eingabe
        assert!(!ok(serde_json::json!({"inputs": [input], "output": out(".bashrc")}), false));
        assert!(!ok(serde_json::json!({"inputs": [input], "output": out("a.rtf"), "format": "docx"}), false));
        assert!(!ok(serde_json::json!({"action": "merge", "inputs": [input], "output": out("m.docx")}), false));
        assert!(!ok(serde_json::json!({"action": "download_language"}), false));
        assert!(!ok(serde_json::json!({"action": "merge", "inputs": [input], "output": out("m.pdf")}), true));
        assert!(!ok(serde_json::json!({"inputs": ["in.pdf"], "output": out("a.docx")}), false));
        assert!(!ok(serde_json::json!({"inputs": [input], "output": format!("{}/../a.docx", dir.display())}), false));
        assert!(!ok(serde_json::json!({"inputs": [input], "output": "//server/share/a.docx"}), false));
        assert!(!ok(serde_json::json!({"inputs": [out("fehlt.pdf")], "output": out("a.docx")}), false));
        assert!(!ok(serde_json::json!({"inputs": [input], "template": input}), false));
        std::fs::remove_dir_all(&dir).unwrap();
    }
}
