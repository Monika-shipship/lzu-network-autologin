$ErrorActionPreference = "Stop"

function Invoke-RepoPython {
  param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Args
  )

  if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 @Args
    return $LASTEXITCODE
  }

  if (Get-Command python -ErrorAction SilentlyContinue) {
    & python @Args
    return $LASTEXITCODE
  }

  throw "Python 3 was not found in PATH."
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$env:PYTHONPATH = Join-Path $repoRoot "src"
$configPath = Join-Path $repoRoot "config\\settings.local.json"
$runnerPath = Join-Path $repoRoot "scripts\\run-autologin.ps1"
$taskName = "LZU Auto Login"

$configureExitCode = Invoke-RepoPython -m lzu_autologin configure --config $configPath
if ($configureExitCode -ne 0) {
  exit $configureExitCode
}

$userId = "$env:USERDOMAIN\$env:USERNAME"
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$runnerPath`""
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -StartWhenAvailable
$principal = New-ScheduledTaskPrincipal -UserId $userId -LogonType Interactive -RunLevel Limited

Register-ScheduledTask `
  -TaskName $taskName `
  -Action $action `
  -Trigger $trigger `
  -Settings $settings `
  -Principal $principal `
  -Description "Connect campus Wi-Fi and log in to the LZU portal automatically." `
  -Force | Out-Null

Start-ScheduledTask -TaskName $taskName
Write-Host "Scheduled task '$taskName' has been installed and started once."
