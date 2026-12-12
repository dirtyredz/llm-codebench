<#
.SYNOPSIS
  Shared plumbing for the scripts/buildhost/*.ps1 scripts (dot-source it; it defines functions only).

.DESCRIPTION
  Pattern copied from ~/.claude/templates/scripts/owner-run.ps1 (logs to <repo>\.tmp\logs, one final
  "OK (exit 0)" / "FAILED (exit N)" line) plus buildhost transport: ssh/scp to the `buildhost` host and running a staged
  script inside the dedicated `codebench` WSL2 distro through remote/run-wsl.ps1.

  Functions: Initialize-BuildhostRun, Write-Log, Complete-BuildhostRun, Invoke-buildhost, Send-ToBuildhost, Receive-FromBuildhost,
  Sync-BuildhostBin, Sync-BuildhostReadme, Invoke-BuildhostWsl.
#>
$script:BuildhostRoot = 'G:\llm-codebench-ci'
$script:BuildhostRootFwd = 'G:/llm-codebench-ci'
$script:BuildhostDryRun = $false

function Initialize-BuildhostRun([string]$Name, [bool]$DryRun) {
  $script:BuildhostDryRun = $DryRun
  $script:ScriptsDir = $PSScriptRoot
  $dir = $PSScriptRoot
  while ($dir -and -not (Test-Path -LiteralPath (Join-Path $dir '.git'))) { $dir = Split-Path -Parent $dir }
  if (-not $dir) { throw "No repo root (.git) above $PSScriptRoot" }
  $script:RepoRoot = $dir
  $logDir = Join-Path $dir '.tmp/logs'
  New-Item -ItemType Directory -Path $logDir -Force | Out-Null
  $script:LogFile = Join-Path $logDir ('{0}-{1}-{2}.log' -f $Name, (Get-Date -Format 'yyyyMMdd-HHmmss'), $PID)
  if ($DryRun) { Write-Log 'DRY RUN: read-only probes run, nothing on buildhost is changed' }
}

function Write-Log([string]$Message) {
  $line = '{0} {1}' -f (Get-Date -Format 'HH:mm:ss'), $Message
  Write-Host $line
  Add-Content -LiteralPath $script:LogFile -Value $line -Encoding UTF8
}

function Complete-BuildhostRun([int]$Code, [string]$Reason) {
  if ($Reason) { Write-Log "STOPPED: $Reason" }
  $final = if ($Code -eq 0) { "OK (exit 0) log: $($script:LogFile)" } else { "FAILED (exit $Code) log: $($script:LogFile)" }
  Add-Content -LiteralPath $script:LogFile -Value $final -Encoding UTF8
  Write-Host $final
  exit $Code
}

# Runs a native command, teeing output to console and log; returns its exit code.
function Invoke-Logged([string]$Exe, [string[]]$Arguments) {
  Write-Log ('> {0} {1}' -f $Exe, ($Arguments -join ' '))
  $prev = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try {
    & $Exe @Arguments 2>&1 | ForEach-Object { Write-Log (([string]$_) -replace "`0", '') }
    return [int]$LASTEXITCODE
  } finally { $ErrorActionPreference = $prev }
}

# Runs a command on buildhost (its ssh shell is PowerShell). With -Mutating, a dry run only prints it.
function Invoke-buildhost([string]$Command, [switch]$Mutating) {
  if ($Mutating -and $script:BuildhostDryRun) { Write-Log "[dry-run] would run on buildhost: $Command"; return 0 }
  return (Invoke-Logged 'ssh' @('-q', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', 'buildhost', $Command))
}

function Send-ToBuildhost([string[]]$LocalPath, [string]$RemoteDirFwd, [switch]$Recurse) {
  if ($script:BuildhostDryRun) { Write-Log "[dry-run] would copy $($LocalPath -join ', ') -> buildhost:$RemoteDirFwd"; return 0 }
  $a = @('-q'); if ($Recurse) { $a += '-r' }
  return (Invoke-Logged 'scp' ($a + $LocalPath + @("buildhost:$RemoteDirFwd")))
}

function Receive-FromBuildhost([string]$RemotePathFwd, [string]$LocalDir) {
  New-Item -ItemType Directory -Force $LocalDir | Out-Null
  return (Invoke-Logged 'scp' @('-q', '-r', "buildhost:$RemotePathFwd", $LocalDir))
}

# Stages remote/* and sandbox/Dockerfile into G:\llm-codebench-ci\bin, polyglot/* into bin\polyglot on buildhost.
function Sync-BuildhostBin {
  $code = Invoke-buildhost "New-Item -ItemType Directory -Force $($script:BuildhostRoot)\bin, $($script:BuildhostRoot)\runs, $($script:BuildhostRoot)\logs | Out-Null" -Mutating
  if ($code -ne 0) { return $code }
  $files = @(Get-ChildItem (Join-Path $script:ScriptsDir 'remote') -File | ForEach-Object { $_.FullName }) +
           (Join-Path $script:ScriptsDir 'sandbox/Dockerfile')
  $code = Send-ToBuildhost $files "$($script:BuildhostRootFwd)/bin/"
  if ($code -ne 0) { return $code }
  $code = Invoke-buildhost "New-Item -ItemType Directory -Force $($script:BuildhostRoot)\bin\polyglot | Out-Null" -Mutating
  if ($code -ne 0) { return $code }
  $polyglot = @(Get-ChildItem (Join-Path $script:ScriptsDir 'polyglot') -File | ForEach-Object { $_.FullName })
  $code = Send-ToBuildhost $polyglot "$($script:BuildhostRootFwd)/bin/polyglot/"
  if ($code -ne 0) { return $code }
  return (Sync-BuildhostReadme)
}

# Runs a staged script inside the codebench distro via remote/run-wsl.ps1. Returns the script's exit code.
function Invoke-BuildhostWsl([string]$Script, [string]$ScriptArgs, [switch]$Session, [string]$Name, [int]$TimeoutSec = 1800) {
  $cmd = "powershell -NoProfile -ExecutionPolicy Bypass -File $($script:BuildhostRoot)\bin\run-wsl.ps1 -Script /mnt/g/llm-codebench-ci/bin/$Script -Name $Name -TimeoutSec $TimeoutSec"
  if ($ScriptArgs) { $cmd += " -ScriptArgs $ScriptArgs" }
  if ($Session) { $cmd += ' -Session' }
  return (Invoke-buildhost $cmd -Mutating)
}

# Copies scripts/buildhost/README.md to G:\llm-codebench-ci\README.md (the folder README the buildhost sharing rules require).
function Sync-BuildhostReadme {
  return (Send-ToBuildhost (Join-Path $script:ScriptsDir 'README.md') "$($script:BuildhostRootFwd)/README.md")
}
