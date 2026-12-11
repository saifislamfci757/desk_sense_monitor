param([string]$Compiler = "", [string]$Version = "1.0.0")
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if ($Version -notmatch '^\d+\.\d+\.\d+$') { throw 'Version must look like 1.0.0' }
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Create .venv and install requirements + pyinstaller first.' }
if (-not $Compiler) {
    $candidates = @(
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
    )
    $Compiler = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $Compiler) {
        $found = Get-Command ISCC.exe -ErrorAction SilentlyContinue
        if ($found) { $Compiler = $found.Source }
    }
}
if (-not $Compiler -or -not (Test-Path -LiteralPath $Compiler)) {
    throw 'Install Inno Setup 6, or pass -Compiler with the full path to ISCC.exe.'
}
foreach ($model in @('face_landmarker.task', 'pose_landmarker_lite.task')) {
    if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot "models\$model"))) {
        throw "Missing models\$model. Download the models before building."
    }
}
& $python branding.py
if ($LASTEXITCODE -ne 0) { throw 'Logo generation failed.' }
& $python -m unittest -q
if ($LASTEXITCODE -ne 0) { throw 'Tests failed.' }
& $python -m PyInstaller --noconfirm --windowed --onedir --name DeskSenseMonitor --icon assets/app.ico --collect-all mediapipe --collect-all pystray --add-data 'models;models' desktop.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed.' }
& $Compiler "/DAppVersion=$Version" installer.iss
if ($LASTEXITCODE -ne 0) { throw 'Installer compilation failed.' }
Write-Host "Installer ready: $PSScriptRoot\release\DeskSenseMonitor-Setup-$Version.exe"
