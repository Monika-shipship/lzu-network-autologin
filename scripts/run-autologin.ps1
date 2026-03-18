param(
  [switch]$VerboseLog
)

$VerbosePreference = "SilentlyContinue"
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

$arguments = @("-m", "lzu_autologin", "run", "--config", $configPath)
if ($VerboseLog) {
  $arguments += "--verbose"
}

$exitCode = Invoke-RepoPython @arguments
exit $exitCode
