$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$compiler = Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'
if (!(Test-Path $compiler)) {
    choco install innosetup -y --no-progress
    if ($LASTEXITCODE) {throw 'Inno Setup installation failed'}
}
& "$PSScriptRoot\make-icon.ps1"
python -m PyInstaller --icon SalesFlow.ico --noconfirm --clean --onedir --windowed --name SalesFlow --paths ..\sales-flow-rc2 --add-data "ui;ui" --collect-all telethon --collect-all segno --exclude-module PIL.ImageMath --exclude-module PIL._imagingmath --collect-all pypdfium2_raw --collect-all pypdfium2 --hidden-import PIL.PdfImagePlugin --hidden-import PIL.WebPImagePlugin --hidden-import win32timezone --hidden-import servicemanager --hidden-import win32serviceutil --hidden-import win32security windows.py
if ($LASTEXITCODE) { throw 'PyInstaller failed' }
& $compiler /Qp setup.iss
if ($LASTEXITCODE) { throw 'Installer build failed' }
$file = 'SalesFlow-0.1.11-Setup-x64.exe'
$hash = (Get-FileHash "output\$file" -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  $file" | Set-Content "output\$file.sha256" -Encoding ascii
Write-Host "SHA256 $hash"
