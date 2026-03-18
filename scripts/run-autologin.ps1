param(
  [switch]$VerboseLog,
  [string]$ConfigPath
)

$VerbosePreference = "SilentlyContinue"
$ErrorActionPreference = "Stop"

function Invoke-RepoPython {
  param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$CommandArgs
  )

  if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 @CommandArgs | Out-Host
    return $LASTEXITCODE
  }

  if (Get-Command python -ErrorAction SilentlyContinue) {
    & python @CommandArgs | Out-Host
    return $LASTEXITCODE
  }

  throw "Python 3 was not found in PATH."
}

function Invoke-RepoApp {
  param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$CommandArgs
  )

  $exePath = Join-Path $repoRoot "dist\lzu-autologin.exe"
  if (Test-Path $exePath) {
    & $exePath @CommandArgs | Out-Host
    return $LASTEXITCODE
  }

  $launcherPath = Join-Path $repoRoot "launcher.py"
  return Invoke-RepoPython $launcherPath @CommandArgs
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$arguments = @("run")
if ($ConfigPath) {
  $arguments += @("--config", $ConfigPath)
}
if ($VerboseLog) {
  $arguments += "--verbose"
}

$exitCode = Invoke-RepoApp @arguments
exit $exitCode
