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
  Restart-Service SalesFlowSearch
  Test-Server
  Invoke-VerifiedProcess $installer '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=upgrade.log'
  Test-Server
  Invoke-VerifiedProcess "$root\unins000.exe" '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
  if (Get-Service SalesFlowSearch -ErrorAction SilentlyContinue) {throw 'Service still registered'}
  Write-Host 'Install, restart, upgrade and removal verified.'
} catch {
  Get-Content "$root\setup-error.log",install.log,upgrade.log -ErrorAction SilentlyContinue -Tail 18
  Get-WinEvent -FilterHashtable @{LogName='Application';StartTime=(Get-Date).AddMinutes(-4)} -MaxEvents 10 -ErrorAction SilentlyContinue | Where-Object {$_.Message -match 'SalesFlow|Sales Flow'} | Format-List Message
  throw
}
