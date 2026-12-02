#!/usr/bin/env python3
"""Lädt Sprachdaten mit SHA-256-Prüfung. Aufruf: python scripts/tessdata.py ZIELORDNER deu eng osd"""
import hashlib
import shutil
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
from tessdata_sums import SHA256, URL  # noqa: E402


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch(name: str, target: Path, cache: Path | None = None) -> None:
    """Holt NAME nach TARGET. Ein Cache wird nur genutzt, wenn seine Prüfsumme stimmt."""
    expected = SHA256.get(name) or sys.exit(f"Keine Prüfsumme für {name} in engine/tessdata_sums.py")
    source = cache / name if cache else target
    if not (source.exists() and sha256(source) == expected):
        print(f"    {URL}{name}")
        source.parent.mkdir(parents=True, exist_ok=True)
        part = source.with_name(source.name + ".part")
        with urllib.request.urlopen(URL + name, timeout=300) as response, part.open("wb") as handle:
            shutil.copyfileobj(response, handle)
        if (actual := sha256(part)) != expected:
            part.unlink()
            sys.exit(f"Prüfsumme falsch für {name}: {actual}")
        part.replace(source)
    if source != target:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    for lang in sys.argv[2:]:
        fetch(f"{lang}.traineddata", folder / f"{lang}.traineddata")
