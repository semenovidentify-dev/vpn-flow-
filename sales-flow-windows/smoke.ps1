$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Disposable hosted Windows runner required.' }
$root = "$env:ProgramFiles\SalesFlowPC"
$exe = "$root\SalesFlow.exe"
$installer = "$PSScriptRoot\output\SalesFlow-0.1.11-Setup-x64.exe"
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
  Write-Host 'Packaged PNG/PDF workers verified, ImageMath modules absent.'
  $service = Get-CimInstance Win32_Service -Filter "Name='SalesFlowSearch'"
  if ($service.State -ne 'Running' -or $service.StartMode -ne 'Auto' -or $service.StartName -notmatch 'LocalService$') { throw 'Wrong account, state or startup mode' }
  foreach ($port in @(47824,47825)) {
    $ips = @(Get-NetTCPConnection -LocalPort $port -State Listen)
    if ($ips.Count -ne 1 -or $ips[0].LocalAddress -ne '127.0.0.1') {throw "Unsafe listener $port"}
  }
  Write-Host 'Service, authenticated panel and loopback verified.'
}
function Test-Recovery {
  if ($env:GITHUB_ACTIONS -ne 'true') {throw 'Destructive fault test is CI-only'}
  $policy = (& sc.exe qfailure SalesFlowSearch | Out-String)
  if ($LASTEXITCODE) {throw 'Cannot read SCM recovery policy'}
  foreach ($delay in @(10000,30000,60000)) {
    if ($policy -notmatch "(?i)RESTART[^\r\n]*$delay") {throw "Missing restart delay $delay"}
  }
  $flags = (& sc.exe qfailureflag SalesFlowSearch | Out-String)
  if ($LASTEXITCODE -or $flags -notmatch '(?i)TRUE|:\s*1\s*$') {throw 'Non-crash failure recovery flag not enabled'}
  Stop-Service SalesFlowSearch
  # The first crash restart is 10 seconds. A clean user stop must not trigger it.
  Start-Sleep -Seconds 13
  if ((Get-Service SalesFlowSearch).Status -ne 'Stopped') {throw 'Intentional stop unexpectedly restarted service'}
  Write-Host 'Intentional stop remained stopped.'
  $settings = "$root\State\settings.json"
  '{"mode":"search","sources":[{"title":"CI recovery fixture","id":"recovery-fixture","chat_id":-100003,"enabled":false}]}' | Set-Content $settings -Encoding ascii
  Start-Service SalesFlowSearch
  Test-Server
  $service = Get-CimInstance Win32_Service -Filter "Name='SalesFlowSearch'"
  $oldPid = $service.ProcessId
  $process = Get-Process -Id $oldPid
  if (!$oldPid -or $process.Path -ne $exe) {throw 'Refuse to terminate unexpected process'}
  # Crash the verified isolated service process, not the SCM or any user's server.
  Stop-Process -Id $oldPid -Force
  $deadline = (Get-Date).AddSeconds(90)
  do {
    Start-Sleep -Milliseconds 500
    $current = Get-CimInstance Win32_Service -Filter "Name='SalesFlowSearch'"
    if ($current.State -eq 'Running' -and $current.ProcessId -ne 0 -and $current.ProcessId -ne $oldPid) {break}
  } while ((Get-Date) -lt $deadline)
  if ($current.State -ne 'Running' -or !$current.ProcessId -or $current.ProcessId -eq $oldPid) {throw 'SCM did not restart crashed service'}
  Test-Server
  if ((Get-Content $settings -Raw | ConvertFrom-Json).sources[0].id -ne 'recovery-fixture') {throw 'Recovery lost settings'}
  Write-Host 'Forced service crash recovered with a new PID, authenticated panel and retained fixture settings.'
}

if ((Test-Path $root) -or (Get-Service SalesFlowSearch -ErrorAction SilentlyContinue)) { throw 'Not an empty runner.' }
try {
  Invoke-VerifiedProcess $installer '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=install.log'
  Test-Server
  $short = Join-Path ([Environment]::GetFolderPath('CommonDesktopDirectory')) 'Sales Flow.lnk'
  if (!(Test-Path $short)) { throw 'Desktop shortcut missing' }
  $target = (New-Object -ComObject WScript.Shell).CreateShortcut($short).TargetPath
  if ($target -ne $exe) { throw 'Invalid desktop shortcut' }
  python installed_check.py
  if ($LASTEXITCODE) {throw 'Installed panel failed browser test'}
  Test-Recovery
  Restart-Service SalesFlowSearch
  Test-Server
  Invoke-VerifiedProcess $installer '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=upgrade.log'
  Test-Server
  Uninstall-TestInstance
  Write-Host 'Install, restart, upgrade and removal verified.'
  if (!(Test-Path "$root\State\settings.json")) {throw 'Uninstall lost user settings'}
  Rename-Item -LiteralPath "$root\State" -NewName 'State-CI-retained'
  $previous = "$PSScriptRoot\previous\SalesFlow-0.1.10-Setup-x64.exe"
  if (!(Test-Path $previous)) { throw 'Missing 0.1.10 installer' }
  if (Test-Path $previous) {
    $oldHash=(Get-FileHash -Algorithm SHA256 $previous).Hash.ToLowerInvariant()
    if ($oldHash -ne '671b133248f715e0fabbd6b0edcdfcfe0adf1e323027a3b54d4365726f091b7c') {
      throw 'Unexpected previous installer hash'
    }
    Invoke-VerifiedProcess $previous '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=old.log'
    Invoke-VerifiedProcess $exe '--probe'
    Stop-Service SalesFlowSearch
    # Synthetic source only. No account, external network traffic or credentials.
    $settings = "$root\State\settings.json"
    '{"mode":"search","owner_user_id":89,"sources":[{"title":"CI mock","id":"fixture","chat_id":-100001,"enabled":false}]}' | Set-Content $settings -Encoding ascii
    python checks/migration.py seed
    if ($LASTEXITCODE) {throw 'Old DB fixture failed'}
    Invoke-VerifiedProcess $installer '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=fromold.log'
    python checks/migration.py verify
    if ($LASTEXITCODE) {throw 'DB migration check failed'}
    $backupAcl = Get-Acl "$root\Backups"
    $allowed = @('S-1-5-18','S-1-5-32-544')
    if (!$backupAcl.AreAccessRulesProtected) {throw 'Backup inherited access'}
    foreach ($rule in $backupAcl.Access) {
      $sid = $rule.IdentityReference.Translate([System.Security.Principal.SecurityIdentifier]).Value
      if ($sid -notin $allowed) { throw 'Backup ACL too permissive' }
    }
    Write-Host 'Protected backup verified.'

    Test-Server
    if ((Get-Content $settings -Raw | ConvertFrom-Json).sources[0].id -ne 'fixture') { throw 'Lost old settings' }
    python installed_check.py
    if ($LASTEXITCODE) {throw 'Upgrade failed browser test'}
    Uninstall-TestInstance
    Write-Host 'Verified 0.1.10 -> 0.1.11 upgrade with source, history, cursor, backup and preserved settings.'
  }
} catch {
  Get-Content "$root\setup-error.log",install.log,upgrade.log,old.log,fromold.log -ErrorAction SilentlyContinue -Tail 18
  Get-WinEvent -FilterHashtable @{LogName='Application';StartTime=(Get-Date).AddMinutes(-4)} -MaxEvents 10 -ErrorAction SilentlyContinue | Where-Object {$_.Message -match 'SalesFlow|Sales Flow'} | Format-List Message
  throw
}
