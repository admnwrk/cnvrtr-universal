# Changelog

All notable changes to Cnvrtr Universal. Detailed release notes in German are in [docs/releases/](docs/releases/).

## Unreleased

### Added
- Deploy version for silent deployment with a license: `Setup.exe /S /ALLUSERS /EMAIL=… /CODE=…`, `msiexec … EMAIL=… CODE=…` and `--install-license --email … --code …` on macOS and Linux. The license is checked before it is stored and then applies to every user of the computer; `--remove-license` removes it. Only Company and Unlimited Licenses can be installed for the whole computer (exit code 7 otherwise). The deploy version is built with every release and uploaded to adminwerk.com for buyers of those licenses; the public installers on GitHub do not have these switches.
- The Windows Setup can install for all users (`/ALLUSERS`) or the current user.

### Security
- Machine-wide license on Windows: the license folder in ProgramData is recreated with restricted permissions and checked for links before writing, so a prepared folder can no longer redirect the installer's write. Temporary files get random names and are never written through an existing link.
- The Setup passes email and code to the app through environment variables instead of a command line; `/CODEFILE=`, MSI `CODEFILE` and `--code-file` read the code from a file. Machine-wide licenses need the email binding.
- Limits against crafted input: Word templates (50 MB unpacked, 2000 parts, compression ratio), PDF merging (200 files, 1000 pages), language downloads (40 MB, HTTPS-only redirects, streamed checksum).
- The click-free self-test (`CNVRTR_SMOKE`) is only compiled into test builds.
- User license files are readable by the owner only.
- Builds use a fixed Rust version (1.100.1), check the Tesseract version, list SHA-256 checksums of all bundled binaries and publish GitHub build provenance attestations for the installers.
- Updated pypdfium2 5.16.0, Tesseract 5.5.6, jpeg-turbo 3.2.2 and further Python and Rust dependencies.
- Findings and their status are kept in [docs/PRUEFBUCH.md](docs/PRUEFBUCH.md).

### Changed
- License tiers are now shown as Single License, Company License and Unlimited License (formerly Private License and Big Company License).

## 0.4.8 – 2026-12-12

### Changed
- Updated Rust dependencies, including tokio 1.54.2, indexmap 2.15, cookie 0.18.4 and socket2 0.6.7; built with Rust 1.100.1.
- The bundled engine runs on Python 3.14.11. The engine also passes all tests on Python 3.15; the installers stay on 3.14 until every build dependency ships packages for 3.15.
- Build workflow: install-action 2.91.0, pinned to its commit ID.
- Build: pip-licenses 6.0.2 is excluded, its license-text output is broken; 6.0.1 is used.

## 0.4.7 – 2026-12-10

### Changed
- The bundled engine runs on Python 3.14 instead of 3.13 on all platforms.
- Updated Rust dependencies, including serde 1.0.230 (1.0.229 was yanked), hyper 1.13.1, webkit2gtk 3.1 and muda 0.22.2; updated Python packages idna 3.21 and PyInstaller hooks 2026.11.
- Build workflow: install-action 2.90.19 and setup-uv 10.4.2, pinned to commit IDs.

## 0.4.6 – 2026-12-08

### Added
- License window: enter the email address used for the purchase together with the code. Once active it shows the license (type, seats), email, order number and the code to copy; the code can be removed.
- "Lost your code?" link to adminwerk.com/en/lizenz/ to have all codes for an email address sent again.

### Changed
- Codes follow the adminwerk license specification 1.1: license type, program (`cnvrtr` or `*`) and block list are checked; purchase codes carry a mail check value and only activate with the matching email. Supporter codes and earlier codes keep working without an email.
- Wording "Supporter or license code"; the quit reminder mentions that companies need a license.

## 0.4.5 – 2026-12-02

### Added
- 20 more OCR languages to download: Czech, Slovak, Hungarian, Romanian, Croatian, Slovenian, Bulgarian, Ukrainian, Greek, Danish, Swedish, Norwegian, Finnish, Estonian, Latvian, Lithuanian, Catalan, Vietnamese, Korean and Chinese (traditional). Each is checked against a fixed SHA-256 checksum.
- The font fields offer every font installed on the computer (Windows, macOS, Linux), not just a fixed list.
- Explanation under Settings → Text → Fonts of what the font settings do, and a notice when a Word template takes over.
- Test for Word templates and font names, also in the build workflow.

### Changed
- With a Word template, the page format and margins now come from the template instead of the source; the page format setting is greyed out with a note.
- The language list in the settings shows included and downloaded languages; the others sit under a collapsible "Download more languages", sorted alphabetically in the interface language. Template and font settings are visible without scrolling.
- The app's Help → Website and donation links point to the new project page [adminwerk.com/en/programme/cnvrtr](https://adminwerk.com/en/programme/cnvrtr/). Both READMEs link it, and the native Mac app is now at /programme/cnvrtr/macos/.
- The READMEs describe Word templates as a feature of their own: what is taken from the template and what is not.

### Security
- Font names and sizes from the interface are checked by the engine: no control characters or characters that would break the RTF font table, sizes 6–48 pt.

## 0.4.4 – 2026-12-02

### Added
- Download links in both READMEs that always point to the newest release, with fixed file names and a `SHA256SUMS` file.
- The macOS build is signed with a Developer ID and notarized by Apple, so it opens without a Gatekeeper warning.

### Changed
- On a Mac, the READMEs recommend the native Cnvrtr app; the macOS build here stays available for people who know Cnvrtr Universal from Windows or Linux.
- Releases are no longer marked as pre-releases on GitHub, because the "latest" links skip those. The project status stays pre-release.

### Fixed
- The bundled Python library is stored as a single file instead of a framework, so its signature survives packaging.

## 0.4.3 – 2026-12-02

### Changed
- Installers are about 11 MB smaller: the unused orientation-detection data (`osd.traineddata`) and three Python modules the engine never imports (`yaml`, `charset_normalizer`, `certifi`) are no longer bundled.
- README in English, with a German version in [README.de.md](README.de.md). Both list the included and downloadable OCR languages.

### Added
- Test for umlauts and ß with the default language setting German + English, also in the build workflow.

## 0.4.2 – 2026-12-02

### Security
- Every request from the user interface is checked before it reaches the engine: local absolute paths only, no network paths, document and image types only.
- "Open" and "Show in folder" only work for files the app has just created.
- Limits against crafted files: at most 1000 pages per file, 120 megapixels per page, 72–600 dpi.
- Language data is verified with SHA-256 in the app, the build and the workflow.
- The installed app only starts its bundled Tesseract, never one found in the search path.
- Stricter supporter-code signature check; ed25519-dalek 3 (fixes RUSTSEC-2026-0620).
- GitHub Actions pinned to commit IDs; the release script only accepts HTTPS.

### Added
- First installers for Windows and Linux, built with GitHub Actions.

## 0.4.1 – 2026-12-01

### Added
- MIT License with an explicit disclaimer of liability, viewable in the app under Help → About Cnvrtr → License.

### Changed
- Updated Tauri 2.13, pypdfium2, lxml, numpy and Tesseract 5.5.5; Python 3.14 allowed.

## 0.4.0 – 2026-11-07

### Added
- Donations and supporter code as in the Mac app; the same code works in both.
- Reminder when quitting, Help menu with website, source code, email and About.

### Removed
- AI correction and its keychain integration. The app no longer sends document content anywhere.

## 0.3.0 – 2026-11-06

### Added
- Paragraphs, alignment and headings instead of single lines, including two columns and § headings.
- Running headers and footers removed, paragraphs joined across pages.
- Bold, italic, underline, strikethrough, superscript and subscript per word from PDFs with a text layer.
- RTF and ODT output next to DOCX, each with tables.
- Word templates (.dotx, .docx), fonts and sizes per level; page size from the source or set by hand.
- Several files into one document or one each, merging PDFs; drag and drop, pasting images, cancel and progress.
- Seven more OCR languages to download once.
- AI correction via several providers (removed again in 0.4.0).
- Interface in German, English, French, Spanish and Italian, light and dark appearance.

## 0.2.0 – 2026-11-06

### Added
- Tables with visible lines become real Word tables, including merged cells, for PDFs with a text layer and for scans.

## 0.1.1 – 2026-11-06

### Fixed
- PDFs whose text layer contains control characters could not be converted.

## 0.1.0 – 2026-11-06

### Added
- First pre-release: PDFs and images to DOCX via Tesseract; PDFs with a text layer are read directly.
