#!/usr/bin/env python3
"""Lädt die Installer aus dist/ in ein Forgejo-Release hoch.

  FORGEJO_TOKEN=… python3 scripts/release.py --server https://git.example.org --repo BESITZER/REPO --tag v0.1.0
Ohne --publish zeigt das Skript nur an, was es täte. Vorhandene Dateien gleichen Namens werden nicht überschrieben.
"""
import argparse
import json
import mimetypes
import os
import sys
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def api(base: str, token: str, method: str, path: str, data=None, content_type="application/json"):
    body = json.dumps(data).encode() if isinstance(data, dict) else data
    request = urllib.request.Request(base + path, data=body, method=method, headers={
        "Authorization": f"token {token}", "Content-Type": content_type, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=1800) as response:
            return json.loads(response.read() or b"null")
    except urllib.error.HTTPError as err:
        if err.code == 404 and method == "GET":
            return None
        sys.exit(f"Forgejo meldet {err.code} bei {method} {path}: {err.read().decode(errors='replace')[:300]}")


def main() -> None:
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    parser = argparse.ArgumentParser()
    parser.add_argument("--server", default=os.environ.get("FORGEJO_SERVER"), required="FORGEJO_SERVER" not in os.environ,
                        help="Forgejo-Adresse, z. B. https://git.example.org (oder FORGEJO_SERVER)")
    parser.add_argument("--repo", default=os.environ.get("FORGEJO_REPO"), required="FORGEJO_REPO" not in os.environ,
                        help="BESITZER/REPO (oder FORGEJO_REPO)")
    parser.add_argument("--tag", default=f"v{version}")
    parser.add_argument("--final", action="store_true", help="nicht als Vorabversion markieren")
    parser.add_argument("--publish", action="store_true", help="wirklich hochladen")
    args = parser.parse_args()
    if not args.server.startswith("https://"):
        sys.exit("--server muss mit https:// beginnen, sonst ginge der Token unverschlüsselt über das Netz.")

    # Nur Installer der Version dieses Tags, auch wenn dist/ ältere enthält.
    wanted = args.tag.removeprefix("v")
    files = sorted(f for f in (ROOT / "dist").glob("*") if f.is_file() and f"_{wanted}" in f.name)
    if not files:
        sys.exit(f"Keine Installer für {wanted} in dist/. Bitte zuerst scripts/build.py ausführen.")
    print(f"Release {args.tag} in {args.server}/{args.repo}:")
    for file in files:
        print(f"  {file.name}  ({file.stat().st_size / 1e6:.0f} MB)")
    if not args.publish:
        print("Probelauf: nichts hochgeladen. Zum Hochladen --publish ergänzen.")
        return

    token = os.environ.get("FORGEJO_TOKEN") or sys.exit("Umgebungsvariable FORGEJO_TOKEN fehlt.")
    base = f"{args.server}/api/v1/repos/{args.repo}"
    release = api(base, token, "GET", f"/releases/tags/{urllib.parse.quote(args.tag)}")
    if release is None:
        notes = ROOT / "docs" / "releases" / f"{args.tag}.md"
        release = api(base, token, "POST", "/releases", {
            "tag_name": args.tag, "name": f"Cnvrtr Universal {args.tag}", "prerelease": not args.final,
            "body": notes.read_text(encoding="utf-8") if notes.exists() else ""})
    existing = {asset["name"] for asset in release.get("assets", [])}
    for file in files:
        if file.name in existing:
            print(f"  übersprungen, schon vorhanden: {file.name}")
            continue
        print(f"  lade hoch: {file.name}", flush=True)
        kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        query = urllib.parse.urlencode({"name": file.name})
        boundary = "cnvrtr-upload-boundary"
        payload = (f'--{boundary}\r\nContent-Disposition: form-data; name="attachment"; filename="{file.name}"\r\n'
                   f"Content-Type: {kind}\r\n\r\n").encode() + file.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        api(base, token, "POST", f"/releases/{release['id']}/assets?{query}", payload,
            f"multipart/form-data; boundary={boundary}")
    print(f"Fertig: {release['html_url']}")


if __name__ == "__main__":
    main()
