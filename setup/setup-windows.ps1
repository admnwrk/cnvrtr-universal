<#
.SYNOPSIS
Richtet Windows 10/11 zum Bauen ein. Fragt vor jeder Installation nach.
.DESCRIPTION
Start aus dem Projektordner, in einer normalen PowerShell (nicht als Administrator):
  powershell -ExecutionPolicy Bypass -File setup\setup-windows.ps1
-ExecutionPolicy Bypass gilt nur für diesen einen Aufruf und ändert keine Systemeinstellung.
.PARAMETER Check
Nur prüfen, nichts installieren.
.PARAMETER Yes
Alle Rückfragen mit Ja beantworten. Windows zeigt für Administratorrechte trotzdem seinen UAC-Dialog.
#>
param([switch]$Check, [switch]$Yes)
$ErrorActionPreference = 'Continue'
$script:Found = @(); $script:Installed = @(); $script:Skipped = @(); $script:Missing = @()

function Update-SessionPath {
    $machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $user = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = "$machine;$user;$env:USERPROFILE\.cargo\bin;$env:USERPROFILE\.local\bin"
}

function Test-Cmd($Name) { [bool](Get-Command $Name -ErrorAction SilentlyContinue) }

function Show-Ok($Name) { $script:Found += $Name; Write-Host "  OK     $Name" -ForegroundColor Green }

function Request-Install($Name, $Purpose, $Source, $License, [bool]$Admin, [scriptblock]$Action, $Shown) {
    if ($Check) { $script:Missing += $Name; Write-Host "  FEHLT  $Name" -ForegroundColor Yellow; return }
    Write-Host ''
    Write-Host '------------------------------------------------------------'
    Write-Host "Fehlt:    $Name"
    Write-Host "Wofür:    $Purpose"
    Write-Host "Quelle:   $Source"
    Write-Host "Lizenz:   $License"
    if ($Admin) { Write-Host 'Rechte:   ADMINISTRATOR nötig. Windows zeigt dafür einen UAC-Dialog.' -ForegroundColor Yellow }
    else { Write-Host 'Rechte:   keine Administratorrechte erforderlich, soweit das Paket das zulässt' }
    Write-Host "Befehl:   $Shown"
    $answer = if ($Yes) { 'j' } else { Read-Host 'Installieren? [j/N]' }
    if ($answer -match '^[jJyY]') {
        & $Action
        $code = $LASTEXITCODE
        Update-SessionPath
        # 3010: Erfolg, Neustart empfohlen
        if ($code -eq 0 -or $code -eq 3010 -or $null -eq $code) {
            $script:Installed += $Name
            if ($code -eq 3010) { Write-Host 'Hinweis: Windows empfiehlt einen Neustart.' -ForegroundColor Yellow }
        } else {
            Write-Host "FEHLER bei $Name (Code $code)." -ForegroundColor Red
            $script:Missing += $Name
        }
    } else { Write-Host 'Übersprungen.'; $script:Skipped += $Name }
}

function Install-Winget($Id, $Name, $Purpose, $License, [bool]$Admin, $Extra = @()) {
    $wingetArgs = @('install', '--id', $Id, '-e', '--source', 'winget', '--accept-package-agreements', '--accept-source-agreements') + $Extra
    Request-Install $Name $Purpose "winget-Paket $Id" $License $Admin { & winget @wingetArgs }.GetNewClosure() ("winget " + ($wingetArgs -join ' '))
}

function Test-Tesseract {
    (Test-Cmd tesseract) -or
    (Test-Path "$env:ProgramFiles\Tesseract-OCR\tesseract.exe") -or
    (Test-Path "$env:LOCALAPPDATA\Programs\Tesseract-OCR\tesseract.exe")
}

function Test-Msvc {
    $vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
    if (-not (Test-Path $vswhere)) { return $false }
    [bool](& $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath)
}

function Test-WebView2 {
    $keys = 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}',
            'HKCU:\Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    foreach ($key in $keys) { if (Test-Path $key) { return $true } }
    return $false
}

$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host 'Bitte in einer normalen PowerShell starten. Für Schritte mit Administratorrechten fragt Windows selbst nach.' -ForegroundColor Yellow
    exit 2
}
Update-SessionPath
Write-Host 'Cnvrtr Universal: Einrichtung für Windows'
Write-Host 'Es wird nichts ohne deine Zustimmung installiert.'

if (-not (Test-Cmd winget)) {
    Write-Host 'winget fehlt. Installiere "App Installer" aus dem Microsoft Store und starte das Skript erneut. Siehe docs/BUILD.md.' -ForegroundColor Red
    exit 2
}
Show-Ok 'winget'

if (Test-Msvc) { Show-Ok 'Visual Studio Build Tools (C++)' }
else {
    Install-Winget 'Microsoft.VisualStudio.2022.BuildTools' 'Visual Studio Build Tools (C++)' 'C++-Compiler und Linker für Rust; rund 4 GB, Dauer bis zu 30 Minuten' 'Microsoft-Lizenz (proprietär, nur Werkzeug); prüfe die Bedingungen für den Einsatz in deiner Organisation' $true `
        @('--override', '--wait --passive --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended')
}

if (Test-WebView2) { Show-Ok 'WebView2 Runtime' }
else { Install-Winget 'Microsoft.EdgeWebView2Runtime' 'WebView2 Runtime' 'zeigt die Oberfläche an; in Windows 11 meist schon vorhanden' 'Microsoft-Lizenz (proprietär)' $true }

if (Test-Tesseract) { Show-Ok 'Tesseract' }
else { Install-Winget 'UB-Mannheim.TesseractOCR' 'Tesseract (UB Mannheim)' 'OCR-Engine, wird in die App kopiert' 'Apache-2.0; enthaltene DLLs je Build prüfen' $true }

if (Test-Cmd uv) { Show-Ok 'uv' }
else { Install-Winget 'astral-sh.uv' 'uv' 'verwaltet Python und die Abhängigkeiten' 'MIT oder Apache-2.0' $false }

if (Test-Cmd cargo) { Show-Ok 'Rust' }
else {
    Install-Winget 'Rustlang.Rustup' 'Rust (rustup)' 'Compiler für die App-Hülle' 'MIT oder Apache-2.0' $false
    Update-SessionPath
}

if (Test-Cmd cargo) {
    & cargo tauri --version *> $null
    if ($LASTEXITCODE -eq 0) { Show-Ok 'Tauri CLI' }
    else {
        Request-Install 'Tauri CLI' 'baut die App und die Installer; das Kompilieren dauert einige Minuten' 'crates.io (tauri-cli)' 'MIT oder Apache-2.0' $false `
            { & cargo install tauri-cli --version '^2' --locked } "cargo install tauri-cli --version ^2 --locked"
    }
} elseif ($Check) { $script:Missing += 'Tauri CLI' }
else { $script:Skipped += 'Tauri CLI (braucht Rust)' }

Write-Host ''
Write-Host '============================================================'
Write-Host "Vorhanden: $($script:Found.Count)  Installiert: $($script:Installed.Count)"
if ($script:Skipped.Count) { Write-Host "Übersprungen: $($script:Skipped -join ', ')" -ForegroundColor Yellow }
if ($script:Missing.Count) { Write-Host "Fehlt: $($script:Missing -join ', ')" -ForegroundColor Yellow }
if ($script:Skipped.Count -or $script:Missing.Count) {
    Write-Host 'Der Build funktioniert erst, wenn alles vorhanden ist. Das Skript kann erneut laufen.'
    exit 1
}
Write-Host 'Alles bereit. Öffne eine neue PowerShell und baue im Projektordner mit:' -ForegroundColor Green
Write-Host '  uv sync; uv run python scripts\build.py'
