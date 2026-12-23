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
- **Straight into your corporate design:** load your company's Word template (.dotx/.docx) and every conversion comes out with its fonts, colours, heading styles, margins, letterhead and footer (see below)
- Page size detected automatically or set by hand; any font installed on your computer can be chosen
- User interface in German, English, French, Spanish and Italian

## Word templates: straight into your corporate design

Under **Settings → Text → Word template** you choose a `.dotx` or `.docx`, for example your company's letter template. From then on, every DOCX comes out in that look:

- **Taken from the template:** the styles *Normal* and *Heading 1–6* (font, size, colour, spacing), page format, margins, header and footer including logo, and the table style *Table Grid* if it exists
- **Removed:** any sample text in the template's body
- **Still from the source:** bold, italic and underline per word
- **Greyed out while a template is active:** the font settings (Settings → Text) and the page format (Settings → Output), each with a note saying so

The template applies to DOCX only; RTF and ODT use the font settings below it.

## Fonts

Under **Settings → Text → Fonts** you set the font, size and bold for each level (headings 1–6, body text, small text). The list offers all fonts installed on your computer, and you can also type any other name.

- A document stores only the **name** of a font, not the font itself. Whoever opens it sees the font only if it is installed on their computer too; otherwise Word or LibreOffice substitutes a similar one.
- With a Word template active, these settings are greyed out: the template's styles decide. They apply again for RTF and ODT or once the template is removed.

## Deploying with a license (administrators)

Full guide for administrators: [adminwerk.com/en/programme/cnvrtr/deployment](https://adminwerk.com/en/programme/cnvrtr/deployment/)

Cnvrtr Universal can be rolled out silently with the license already installed. This works with the **deploy version**, which buyers of a Company or Unlimited License receive via the link in their order confirmation or at [adminwerk.com/en/lizenz](https://adminwerk.com/en/lizenz/) after entering email and license code. The installers on GitHub do not have these switches. You need the email address used for the purchase and the license code. The license then applies to every user on that computer.

| System | Command |
|---|---|
| Windows (Setup) | `Cnvrtr-Universal-Deploy-Windows-x64-Setup.exe /S /ALLUSERS /EMAIL=buyer@example.com /CODE=CNV1.…` |
| Windows (MSI) | `msiexec /i Cnvrtr-Universal-Deploy-Windows-x64.msi /qn EMAIL=buyer@example.com CODE=CNV1.…` |
| macOS (as root, after installing the app) | `"/Applications/Cnvrtr Universal.app/Contents/MacOS/cnvrtr-universal" --install-license --email buyer@example.com --code CNV1.…` |
| Linux (as root, after installing the package) | `cnvrtr-universal --install-license --email buyer@example.com --code CNV1.…` |

- The app checks the code and the email address before anything is written. If they do not match, nothing is stored: the Setup ends with exit code 10, the MSI fails, and `--install-license` returns 3 (invalid code), 4 (email does not match), 5 (code for another program), 6 (could not write, admin rights missing), 7 (Single License, supporter code or a code without email binding: cannot be installed for all users) or 2 (wrong arguments).
- The license is stored in `%ProgramData%\Cnvrtr\license` (Windows), `/Library/Application Support/Cnvrtr/license` (macOS) or `/etc/cnvrtr/license` (Linux). A tool such as Intune, Jamf or Ansible can also place this file directly: first line the email address, second line the code.
- Instead of `/CODE=` you can pass a file containing the code: `/CODEFILE=\\server\share\code.txt` (Setup), `CODEFILE=…` (MSI) or `--code-file …`. The code then does not appear in process lists or deployment logs.
- `--remove-license` removes it again. Users see "Installed for this computer by your administrator" and cannot remove it; a code a user enters themselves takes precedence.
- The code is checked offline. Cnvrtr Universal does not count seats and sends nothing anywhere.
- License tiers: Single License (1 person, not for distribution), Company License (2–49), Unlimited License (50 and more). Installing for the whole computer works with Company and Unlimited only.

## OCR languages

| | Languages |
|---|---|
| **Included** (work offline) | German, English, French, Spanish, Italian |
| **Downloadable** in Settings → Text | Portuguese, Dutch, Polish, Czech, Slovak, Hungarian, Romanian, Croatian, Slovenian, Bulgarian, Ukrainian, Russian, Greek, Danish, Swedish, Norwegian, Finnish, Estonian, Latvian, Lithuanian, Catalan, Turkish, Vietnamese, Japanese, Korean, Chinese (simplified and traditional) |

Downloaded language files come from the [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast) repository (tag 4.1.0). Each file is checked against a fixed SHA-256 checksum before it is used; a file that does not match is discarded.

## Project layout

| Folder | Content |
|---|---|
| `engine/` | Python engine, also usable on its own from the command line |
| `app/` | Tauri user interface |
| `setup/` | Build tool setup per operating system |
| `scripts/` | Build and release |
| `tests/` | Tests for layout, tables, umlauts, templates and hardening |

## License

MIT License with an explicit disclaimer of liability, see [LICENSE](LICENSE). Use at your own risk. In the app, the text is under Help → About Cnvrtr → License.

The licenses of bundled components are listed in `THIRD_PARTY_LICENSES.txt` inside the installer.
