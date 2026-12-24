$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$root = "$env:ProgramFiles\SalesFlowPC"
$exe = "$root\SalesFlow.exe"
$installer = "$PSScriptRoot\output\SalesFlow-Setup-x64.exe"
function Invoke-VerifiedProcess($file, $opts) {
  $p = Start-Process -FilePath $file -ArgumentList $opts -PassThru
  if (!$p.WaitForExit(90000)) { throw "Timeout $file" }
  if ($p.ExitCode -ne 0) {throw "$file exited $($p.ExitCode)"}
}
function Uninstall-TestInstance {
  $key = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\SalesFlowSearchPC_is1'
  $cmd = (Get-ItemProperty -LiteralPath $key -Name UninstallString).UninstallString
  $uninstaller = $cmd.Trim().Trim('"')
  if ((Split-Path -Parent $uninstaller) -ne $root -or (Split-Path -Leaf $uninstaller) -notmatch '^unins[0-9]+\.exe$') {
    throw 'Unexpected uninstaller path'
  }
  Write-Host "Checking registered Windows uninstaller $uninstaller"
  Invoke-VerifiedProcess $uninstaller '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
  for ($i=0; $i -lt 50; $i++) {
    if (!(Test-Path $key) -and !(Test-Path $exe) -and !(Test-Path $uninstaller)) { break }
    Start-Sleep -Milliseconds 200
  }
  if ((Test-Path $key) -or (Test-Path $exe)) { throw 'Application still installed' }
  if (Get-Service SalesFlowSearch -ErrorAction SilentlyContinue) {throw 'Service still registered'}
}
function Test-Server {
  Invoke-VerifiedProcess $exe '--probe'
  $service = Get-CimInstance Win32_Service -Filter "Name='SalesFlowSearch'"
  if ($service.State -ne 'Running' -or $service.StartMode -ne 'Auto' -or $service.StartName -notmatch 'LocalService$') { throw 'Wrong account, state or startup mode' }
  foreach ($port in @(47824,47825)) {
    $ips = @(Get-NetTCPConnection -LocalPort $port -State Listen)
    if ($ips.Count -ne 1 -or $ips[0].LocalAddress -ne '127.0.0.1') {throw "Unsafe listener $port"}
  }
  Write-Host 'Service, authenticated panel and loopback verified.'
}
try {
  Invoke-VerifiedProcess $installer '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=install.log'
  Test-Server
  $short = Join-Path ([Environment]::GetFolderPath('CommonDesktopDirectory')) 'Sales Flow.lnk'
  if (!(Test-Path $short)) { throw 'Desktop shortcut missing' }
  $target = (New-Object -ComObject WScript.Shell).CreateShortcut($short).TargetPath
  if ($target -ne $exe) { throw 'Invalid desktop shortcut' }
  python installed_check.py
  if ($LASTEXITCODE) {throw 'Installed panel failed browser test'}
  Restart-Service SalesFlowSearch
  Test-Server
  Invoke-VerifiedProcess $installer '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=upgrade.log'
  Test-Server
  Uninstall-TestInstance
  Write-Host 'Install, restart, upgrade and removal verified.'
  $previous = "$PSScriptRoot\previous\SalesFlow-Setup-x64.exe"
  if (Test-Path $previous) {
    $oldHash=(Get-FileHash -Algorithm SHA256 $previous).Hash.ToLowerInvariant()
    if ($oldHash -ne '338f58f47f816ba1f9a03553eccf99935a31c7341bd709139dabb5be074e8a6c') {
      throw 'Unexpected previous installer hash'
    }
    Invoke-VerifiedProcess $previous '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=old.log'
    Invoke-VerifiedProcess $exe '--probe'
    Stop-Service SalesFlowSearch
    # Synthetic source only. No account, external network traffic or credentials.
    $settings = "$root\State\settings.json"
    '{"mode":"search","sources":[{"title":"CI mock","id":"fixture","chat_id":-100001,"enabled":false}]}' | Set-Content $settings -Encoding ascii
    Invoke-VerifiedProcess $installer '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=fromold.log'
    Test-Server
    if ((Get-Content $settings -Raw | ConvertFrom-Json).sources[0].id -ne 'fixture') { throw 'Lost old settings' }
    python installed_check.py
    if ($LASTEXITCODE) {throw 'Upgrade failed browser test'}
    Uninstall-TestInstance
    Write-Host 'Verified 0.1.3 -> 0.1.4 upgrade with preserved settings.'
  }
} catch {
  Get-Content "$root\setup-error.log",install.log,upgrade.log,old.log,fromold.log -ErrorAction SilentlyContinue -Tail 18
  Get-WinEvent -FilterHashtable @{LogName='Application';StartTime=(Get-Date).AddMinutes(-4)} -MaxEvents 10 -ErrorAction SilentlyContinue | Where-Object {$_.Message -match 'SalesFlow|Sales Flow'} | Format-List Message
  throw
}
