# Gemeinsame Funktionen für setup-macos.sh und setup-linux.sh.
ASSUME_YES=0; CHECK_ONLY=0
for arg in "$@"; do
  case "$arg" in
    --yes) ASSUME_YES=1 ;;
    --check) CHECK_ONLY=1 ;;
    -h|--help) echo "Aufruf: $0 [--check] [--yes]"; echo "  --check  nur prüfen, nichts installieren"; echo "  --yes    alle Rückfragen mit Ja beantworten"; exit 0 ;;
    *) echo "Unbekannte Option: $arg" >&2; exit 2 ;;
  esac
done
INSTALLED=(); SKIPPED=(); MISSING=(); FOUND=()

# Lädt Pfade von Tools, die im selben Lauf installiert wurden.
refresh_path() {
  [ -x /opt/homebrew/bin/brew ] && eval "$(/opt/homebrew/bin/brew shellenv)"
  [ -x /usr/local/bin/brew ] && eval "$(/usr/local/bin/brew shellenv)"
  export PATH="$HOME/.cargo/bin:$HOME/.local/bin:$PATH"
}

# offer NAME ZWECK QUELLE LIZENZ ADMIN(ja/nein) BEFEHL
offer() {
  local name="$1" purpose="$2" source="$3" license="$4" admin="$5" cmd="$6"
  if [ "$CHECK_ONLY" = 1 ]; then MISSING+=("$name"); echo "  FEHLT  $name"; return; fi
  echo
  echo "------------------------------------------------------------"
  echo "Fehlt:    $name"
  echo "Wofür:    $purpose"
  echo "Quelle:   $source"
  echo "Lizenz:   $license"
  if [ "$admin" = ja ]; then
    echo "Rechte:   ADMINISTRATOR nötig. Es kann nach deinem Passwort gefragt werden."
  else
    echo "Rechte:   keine Administratorrechte, nur dein Benutzerkonto"
  fi
  echo "Befehl:   $cmd"
  local answer=n
  if [ "$ASSUME_YES" = 1 ]; then answer=j
  elif [ -r /dev/tty ]; then read -r -p "Installieren? [j/N] " answer </dev/tty || answer=n
  fi
  case "$answer" in
    [jJyY]*)
      if bash -c "$cmd"; then INSTALLED+=("$name"); refresh_path
      else echo "FEHLER bei der Installation von $name." >&2; MISSING+=("$name"); fi ;;
    *) echo "Übersprungen."; SKIPPED+=("$name") ;;
  esac
}

have() { command -v "$1" >/dev/null 2>&1; }
ok() { FOUND+=("$1"); echo "  OK     $1"; }

summary() {
  echo; echo "============================================================"
  echo "Vorhanden:     ${#FOUND[@]}  Installiert: ${#INSTALLED[@]}"
  if [ ${#SKIPPED[@]} -gt 0 ]; then echo "Übersprungen:  ${SKIPPED[*]}"; fi
  if [ ${#MISSING[@]} -gt 0 ]; then echo "Fehlt:         ${MISSING[*]}"; fi
  if [ ${#SKIPPED[@]} -gt 0 ] || [ ${#MISSING[@]} -gt 0 ]; then
    echo "Der Build funktioniert erst, wenn alles vorhanden ist. Das Skript kann erneut laufen."
    exit 1
  fi
  echo "Alles bereit. Öffne ein neues Terminal und baue im Projektordner mit:"
  echo "  uv sync && uv run python scripts/build.py"
}

# Benutzerweite Tools, auf macOS und Linux gleich.
common_tools() {
  have uv && ok "uv" || offer "uv" "verwaltet Python und die Abhängigkeiten" \
    "https://astral.sh/uv/install.sh" "MIT oder Apache-2.0" nein "curl -LsSf https://astral.sh/uv/install.sh | sh"
  have cargo && ok "Rust" || offer "Rust (rustup)" "Compiler für die App-Hülle" \
    "https://sh.rustup.rs" "MIT oder Apache-2.0" nein "curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal"
  if have cargo && cargo tauri --version >/dev/null 2>&1; then ok "Tauri CLI"
  elif have cargo || [ "$CHECK_ONLY" = 1 ]; then offer "Tauri CLI" "baut die App und die Installer; das Kompilieren dauert einige Minuten" \
    "crates.io (tauri-cli)" "MIT oder Apache-2.0" nein "cargo install tauri-cli --version '^2' --locked"
  else SKIPPED+=("Tauri CLI (braucht Rust)"); fi
}
