#!/usr/bin/env python3
"""Baut Cnvrtr Universal für das aktuelle System. Aufruf: uv run python scripts/build.py

Schritte: Sprachdaten laden, Tesseract einsammeln, Engine packen, Lizenzen erfassen,
Tauri-App bauen, Installer mit SHA-256 nach dist/ kopieren.
"""
import hashlib
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
STAGE = BUILD / "stage"
CACHE = BUILD / "cache"
DIST = ROOT / "dist"
# Ohne osd: Die Engine ruft Tesseract fest mit --psm 6 auf und nutzt die Lageerkennung nie.
LANGS = ["deu", "eng", "fra", "spa", "ita"]
SYSTEM = platform.system()

sys.path.insert(0, str(ROOT / "scripts"))
from tessdata import fetch  # noqa: E402  Download mit SHA-256-Prüfung


def step(message: str) -> None:
    print(f"\n==> {message}", flush=True)


def run(*cmd, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], check=True, **kwargs)


def output(*cmd) -> str:
    return run(*cmd, capture_output=True, text=True).stdout


def tessdata(target: Path) -> None:
    target.mkdir(parents=True)
    for lang in LANGS:
        fetch(f"{lang}.traineddata", target / f"{lang}.traineddata", CACHE)
    fetch("LICENSE", target / "LICENSE", CACHE)


MACHO_MAGIC = {b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca"}


def macho_files(root: Path) -> list[Path]:
    """Alle ausführbaren Mach-O-Dateien unter ROOT, innerste zuerst (Reihenfolge fürs Signieren)."""
    found = []
    for path in root.rglob("*"):
        if path.is_file() and not path.is_symlink():
            with path.open("rb") as handle:
                if handle.read(4) in MACHO_MAGIC:
                    found.append(path)
    return sorted(found, key=lambda p: len(p.parts), reverse=True)


def sign_macos(files: list[Path]) -> None:
    """Mit APPLE_SIGNING_IDENTITY: Developer ID, Hardened Runtime und Zeitstempel, wie es die
    Notarisierung verlangt. Ohne: Ad-hoc-Signatur für lokale Builds."""
    identity = os.environ.get("APPLE_SIGNING_IDENTITY")
    options = ["--sign", identity, "--options", "runtime", "--timestamp"] if identity else ["--sign", "-"]
    for item in files:
        item.chmod(item.stat().st_mode | stat.S_IWUSR)
        run("codesign", "--force", *options, item, capture_output=True)


def macos_deps(binary: Path) -> list[str]:
    lines = output("otool", "-L", binary).splitlines()[1:]
    return [line.strip().split(" (")[0] for line in lines]


def resolve_macos(dep: str, parent: Path) -> Path | None:
    if dep.startswith(("/usr/lib/", "/System/")):
        return None
    if dep.startswith("@"):
        candidate = parent.resolve().parent / Path(dep).name
        return candidate if candidate.exists() else None
    return Path(dep)


def bundle_macos(exe: Path, target: Path) -> list[str]:
    bin_dir, lib_dir = target / "bin", target / "lib"
    bin_dir.mkdir(parents=True)
    lib_dir.mkdir()
    main = bin_dir / "tesseract"
    shutil.copy2(exe.resolve(), main)
    origin = {main: exe.resolve()}
    queue, seen = [main], set()
    while queue:
        current = queue.pop()
        current.chmod(current.stat().st_mode | stat.S_IWUSR)
        prefix = "@executable_path/../lib/" if current == main else "@loader_path/"
        if current != main:
            run("install_name_tool", "-id", f"@rpath/{current.name}", current, capture_output=True)
        for dep in macos_deps(current):
            source = resolve_macos(dep, origin[current])
            if source is None:
                continue
            name = Path(dep).name
            copy = lib_dir / name
            if name not in seen:
                seen.add(name)
                shutil.copy2(source.resolve(), copy)
                origin[copy] = source.resolve()
                queue.append(copy)
            run("install_name_tool", "-change", dep, prefix + name, current, capture_output=True)
    sign_macos([*lib_dir.iterdir(), main])
    return sorted(seen)


def bundle_linux(exe: Path, target: Path) -> list[str]:
    bin_dir, lib_dir = target / "bin", target / "lib"
    bin_dir.mkdir(parents=True)
    lib_dir.mkdir()
    main = bin_dir / "tesseract"
    shutil.copy2(exe.resolve(), main)
    skip = re.compile(r"^(ld-linux|linux-vdso|libc\.|libm\.|libdl\.|librt\.|libpthread\.|libgcc_s\.|libstdc\+\+\.)")
    names = []
    for line in output("ldd", exe.resolve()).splitlines():
        match = re.match(r"\s*(\S+) => (/\S+)", line)
        if match and not skip.match(match[1]):
            shutil.copy2(Path(match[2]).resolve(), lib_dir / match[1])
            names.append(match[1])
    main.chmod(main.stat().st_mode | stat.S_IWUSR)
    run("patchelf", "--set-rpath", "$ORIGIN/../lib", main)
    for lib in lib_dir.iterdir():
        lib.chmod(lib.stat().st_mode | stat.S_IWUSR)
        run("patchelf", "--set-rpath", "$ORIGIN", lib)
    return sorted(names)


def bundle_windows(exe: Path, target: Path) -> list[str]:
    bin_dir = target / "bin"
    bin_dir.mkdir(parents=True)
    source = exe.resolve().parent
    shutil.copy2(source / "tesseract.exe", bin_dir)
    names = []
    for dll in source.glob("*.dll"):
        shutil.copy2(dll, bin_dir)
        names.append(dll.name)
    return sorted(names)


def find_system_tesseract() -> Path:
    found = shutil.which("tesseract")
    if not found and SYSTEM == "Windows":
        for base in (os.environ.get("ProgramFiles", ""), os.environ.get("LOCALAPPDATA", "") + r"\Programs"):
            candidate = Path(base) / "Tesseract-OCR" / "tesseract.exe"
            if candidate.exists():
                found = str(candidate)
                break
    if not found:
        sys.exit("Tesseract fehlt. Bitte zuerst das Setup-Skript aus setup/ ausführen.")
    return Path(found)


def tauri_cli() -> list[str]:
    if shutil.which("cargo") is None:
        sys.exit("Rust/Cargo fehlt. Bitte zuerst das Setup-Skript aus setup/ ausführen.")
    return ["cargo", "tauri"]


def licenses(native: list[str]) -> None:
    text = output(sys.executable, "-m", "piplicenses", "--format=plain-vertical", "--with-license-file",
                  "--no-license-path", "--packages", "pypdfium2", "pillow", "python-docx", "lxml", "typing-extensions",
                  "numpy", "odfpy", "defusedxml", "truststore")
    report = [
        "Cnvrtr Universal: Drittanbieter-Komponenten", "",
        "Tesseract OCR: Apache-2.0", "tessdata_fast: siehe tesseract/tessdata/LICENSE",
        "odfpy: Mehrfachlizenz, hier genutzt unter Apache-2.0", "",
        "Mitgelieferte native Bibliotheken von Tesseract (Lizenzen je Build prüfen):",
        *[f"  {name}" for name in native], "", text,
    ]
    (STAGE / "THIRD_PARTY_LICENSES.txt").write_text("\n".join(report), encoding="utf-8")


def manifest() -> None:
    """SHA-256 aller mitgelieferten Tesseract-Dateien: im Build-Log und im Paket nachvollziehbar,
    welche Binaries aus brew/choco/PPA übernommen wurden."""
    root = STAGE / "tesseract"
    lines = [f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(root).as_posix()}"
             for f in sorted(root.rglob("*")) if f.is_file() and f.parent.name != "tessdata"]
    (STAGE / "BUNDLED_SHA256.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(f"    {line}" for line in lines))


def collect(version: str, dist: Path = DIST) -> None:
    dist.mkdir(exist_ok=True)
    bundle = ROOT / "app" / "target" / "release" / "bundle"
    patterns = {"Darwin": ["dmg/*.dmg"], "Linux": ["deb/*.deb", "appimage/*.AppImage"],
                "Windows": ["nsis/*.exe", "msi/*.msi"]}[SYSTEM]
    found = [f for pattern in patterns for f in bundle.glob(pattern) if version in f.name]
    if not found:
        sys.exit(f"Keine Installer unter {bundle} gefunden.")
    for file in found:
        target = dist / file.name.replace(" ", "-")
        shutil.copy2(file, target)
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        Path(f"{target}.sha256").write_text(f"{digest}  {target.name}\n", encoding="utf-8")
        print(f"    {target.relative_to(ROOT)}  ({target.stat().st_size / 1e6:.0f} MB)")


def main() -> None:
    if SYSTEM not in ("Darwin", "Linux", "Windows"):
        sys.exit(f"Nicht unterstützt: {SYSTEM}")
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    cli = tauri_cli()
    shutil.rmtree(STAGE, ignore_errors=True)
    STAGE.mkdir(parents=True)

    step("Tesseract einsammeln")
    exe = find_system_tesseract()
    bundler = {"Darwin": bundle_macos, "Linux": bundle_linux, "Windows": bundle_windows}[SYSTEM]
    native = bundler(exe, STAGE / "tesseract")
    print(f"    {exe} mit {len(native)} Bibliotheken")

    shown = subprocess.run([str(exe), "--version"], capture_output=True, text=True)
    version_line = (shown.stdout or shown.stderr).strip().splitlines()[0]
    print(f"    {version_line}")
    if not re.match(r"tesseract v?5\.", version_line):
        sys.exit(f"Unerwartete Tesseract-Version: {version_line}")

    step("Sprachdaten laden: " + ", ".join(LANGS))
    tessdata(STAGE / "tesseract" / "tessdata")

    step("Engine packen")
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--name", "cnvrtr_core",
        "--distpath", STAGE, "--workpath", BUILD / "pyi", "--specpath", BUILD / "pyi",
        "--collect-all", "pypdfium2", "--collect-all", "docx", "--collect-submodules", "odf",
        # Von Abhängigkeiten angezogen, von der Engine nie importiert
        "--exclude-module", "yaml", "--exclude-module", "charset_normalizer", "--exclude-module", "certifi",
        "--paths", ROOT / "engine", ROOT / "engine" / "cnvrtr_core.py")

    if SYSTEM == "Darwin":
        step("Engine signieren" + (" mit Developer ID" if os.environ.get("APPLE_SIGNING_IDENTITY") else " (ad hoc)"))
        # Tauri kopiert Ressourcen ohne Symlinks; ein Framework mit aufgelösten
        # Links verliert seine Signatur. Darum die Python-Bibliothek als
        # einzelne Datei ablegen und das Framework-Gerüst entfernen.
        internal = STAGE / "cnvrtr_core" / "_internal"
        lib = internal / "Python"
        if lib.is_symlink():
            real = lib.resolve()
            lib.unlink()
            shutil.copy2(real, lib)
            shutil.rmtree(internal / "Python.framework")
        sign_macos(macho_files(STAGE / "cnvrtr_core"))

    step("Lizenzen erfassen")
    licenses(native)

    step("Prüfsummen der mitgelieferten Binaries")
    manifest()

    step("App bauen (beim ersten Mal mehrere Minuten)")
    run(*cli, "build", cwd=ROOT / "app")

    step("Ergebnis")
    collect(version)

    # Deploy-Variante mit rechnerweiter Lizenz und Installer-Schaltern; nicht im öffentlichen Release.
    if os.environ.get("CNVRTR_DEPLOY") == "1":
        step("Deploy-Variante bauen")
        run(*cli, "build", "--features", "deploy", "--config", "tauri.deploy.conf.json", cwd=ROOT / "app")
        step("Ergebnis Deploy-Variante")
        collect(version, ROOT / "dist-deploy")


if __name__ == "__main__":
    main()
