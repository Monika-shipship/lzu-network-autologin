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

$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
  $versionMatch = Select-String -Path ".\pyproject.toml" -Pattern '^version = "([^"]+)"$'
  if (-not $versionMatch) {
    throw "Project version not found in pyproject.toml."
  }
  $version = $versionMatch.Matches[0].Groups[1].Value

  $installArgs = @("-m", "pip", "install", "-e", ".[build]")
  $installExitCode = Invoke-RepoPython @installArgs
  if ($installExitCode -ne 0) {
    exit $installExitCode
  }

  $buildArgs = @("-m", "PyInstaller", "--noconfirm", "--clean", ".\lzu-autologin.spec")
  $buildExitCode = Invoke-RepoPython @buildArgs
  if ($buildExitCode -ne 0) {
    exit $buildExitCode
  }

  Copy-Item ".\README-trial.txt" ".\dist\README-trial.txt" -Force

  $zipPath = ".\dist\lzu-autologin-v$version-windows-x64.zip"
  if (Test-Path $zipPath) {
    Remove-Item $zipPath -Force
  }

  & tar.exe -a -c -f $zipPath -C ".\dist" "lzu-autologin.exe" "README-trial.txt"
  if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
  }

  Write-Host "Build completed:"
  Write-Host "  EXE: .\dist\lzu-autologin.exe"
  Write-Host "  ZIP: $zipPath"
}
finally {
  Pop-Location
}
