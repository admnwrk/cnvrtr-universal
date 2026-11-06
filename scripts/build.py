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
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
STAGE = BUILD / "stage"
CACHE = BUILD / "cache"
DIST = ROOT / "dist"
LANGS = ["deu", "eng", "fra", "spa", "ita", "osd"]
TESSDATA_TAG = "4.1.0"
TESSDATA_URL = f"https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/{TESSDATA_TAG}/"
SYSTEM = platform.system()


def step(message: str) -> None:
    print(f"\n==> {message}", flush=True)


def run(*cmd, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], check=True, **kwargs)


def output(*cmd) -> str:
    return run(*cmd, capture_output=True, text=True).stdout


def download(url: str, target: Path) -> None:
    if target.exists():
        return
    print(f"    {url}")
    part = target.with_suffix(target.suffix + ".part")
    with urllib.request.urlopen(url, timeout=120) as response, part.open("wb") as handle:
        shutil.copyfileobj(response, handle)
    part.replace(target)


def tessdata(target: Path) -> None:
    target.mkdir(parents=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    for lang in LANGS:
        name = f"{lang}.traineddata"
        download(TESSDATA_URL + name, CACHE / name)
        shutil.copy2(CACHE / name, target / name)
    download(TESSDATA_URL + "LICENSE", CACHE / "tessdata_LICENSE")
    shutil.copy2(CACHE / "tessdata_LICENSE", target / "LICENSE")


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
    for item in [main, *lib_dir.iterdir()]:
        run("codesign", "--force", "--sign", "-", item, capture_output=True)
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


def collect(version: str) -> None:
    DIST.mkdir(exist_ok=True)
    bundle = ROOT / "app" / "target" / "release" / "bundle"
    patterns = {"Darwin": ["dmg/*.dmg"], "Linux": ["deb/*.deb", "appimage/*.AppImage"],
                "Windows": ["nsis/*.exe", "msi/*.msi"]}[SYSTEM]
    found = [f for pattern in patterns for f in bundle.glob(pattern) if version in f.name]
    if not found:
        sys.exit(f"Keine Installer unter {bundle} gefunden.")
    for file in found:
        target = DIST / file.name.replace(" ", "-")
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

    step("Sprachdaten laden: " + ", ".join(LANGS))
    tessdata(STAGE / "tesseract" / "tessdata")

    step("Engine packen")
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--name", "cnvrtr_core",
        "--distpath", STAGE, "--workpath", BUILD / "pyi", "--specpath", BUILD / "pyi",
        "--collect-all", "pypdfium2", "--collect-all", "docx", "--collect-submodules", "odf",
        "--paths", ROOT / "engine", ROOT / "engine" / "cnvrtr_core.py")

    step("Lizenzen erfassen")
    licenses(native)

    step("App bauen (beim ersten Mal mehrere Minuten)")
    run(*cli, "build", cwd=ROOT / "app")

    step("Ergebnis")
    collect(version)


if __name__ == "__main__":
    main()
