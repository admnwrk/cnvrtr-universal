# Cnvrtr Universal

🇩🇪 [Deutsche Version](README.de.md)

Converts PDFs and images, including scans without a text layer, into editable documents (DOCX, RTF, ODT). Runs on Windows, macOS and Linux. Conversion happens entirely on your computer; only downloading additional OCR languages uses the network. There is deliberately no AI integration.

**Status: pre-release.** What changed in each version is listed in the [changelog](CHANGELOG.md).

- **Website:** [adminwerk.com/en/programme/cnvrtr](https://adminwerk.com/en/programme/cnvrtr/)
- **Build it yourself:** [docs/BUILD.md](docs/BUILD.md) (German)

## Download

These links always point to the newest release.

| System | Installer |
|---|---|
| Windows 10/11 (x64) | [Setup (.exe)](https://github.com/admnwrk/cnvrtr-universal/releases/latest/download/Cnvrtr-Universal-Windows-x64-Setup.exe) · [MSI](https://github.com/admnwrk/cnvrtr-universal/releases/latest/download/Cnvrtr-Universal-Windows-x64.msi) |
| Linux (x86_64) | [Debian/Ubuntu (.deb)](https://github.com/admnwrk/cnvrtr-universal/releases/latest/download/Cnvrtr-Universal-Linux-amd64.deb) · [AppImage](https://github.com/admnwrk/cnvrtr-universal/releases/latest/download/Cnvrtr-Universal-Linux-x86_64.AppImage) |
| macOS (Apple Silicon) | [DMG](https://github.com/admnwrk/cnvrtr-universal/releases/latest/download/Cnvrtr-Universal-macOS-arm64.dmg), signed with a Developer ID and notarized by Apple |

Checksums: [SHA256SUMS](https://github.com/admnwrk/cnvrtr-universal/releases/latest/download/SHA256SUMS) · older versions: [all releases](https://github.com/admnwrk/cnvrtr-universal/releases)

**On a Mac, the native app is the better choice:** [Cnvrtr for macOS](https://adminwerk.com/en/programme/cnvrtr/macos/) uses Apple's own text recognition (Vision), is smaller and fits better into macOS. The macOS build here is meant for people who already know Cnvrtr Universal from Windows or Linux and want the same app on their Mac. Supporter codes work in both.

## Features

- PDFs with a text layer are read directly; scans and images (PNG, JPEG, TIFF, BMP) go through OCR with Tesseract
- Output as DOCX, RTF or ODT, with headings, bold, italic and underline per word
- Tables with visible lines become real tables, including merged cells
- Running headers and page numbers are removed, lines are joined into paragraphs
- Batch conversion, merging several files into one document, merging PDFs
- Page size detected automatically or set by hand, Word templates (.docx/.dotx) for styles
- User interface in German, English, French, Spanish and Italian

## OCR languages

| | Languages |
|---|---|
| **Included** (work offline) | German, English, French, Spanish, Italian |
| **Downloadable** in Settings → Text | Portuguese, Dutch, Polish, Turkish, Russian, Japanese, Chinese (simplified) |

Downloaded language files come from the [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast) repository (tag 4.1.0). Each file is checked against a fixed SHA-256 checksum before it is used; a file that does not match is discarded.

## Project layout

| Folder | Content |
|---|---|
| `engine/` | Python engine, also usable on its own from the command line |
| `app/` | Tauri user interface |
| `setup/` | Build tool setup per operating system |
| `scripts/` | Build and release |
| `tests/` | Tests for layout, tables, umlauts and hardening |

## License

MIT License with an explicit disclaimer of liability, see [LICENSE](LICENSE). Use at your own risk. In the app, the text is under Help → About Cnvrtr → License.

The licenses of bundled components are listed in `THIRD_PARTY_LICENSES.txt` inside the installer.
