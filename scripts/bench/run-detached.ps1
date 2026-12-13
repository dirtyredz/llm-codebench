<#
.SYNOPSIS
  Launches scripts\bench\run-comparison.ps1 as a hidden, detached process that outlives the calling session.

.DESCRIPTION
  Creates the process through WMI Win32_Process.Create with ShowWindow=0 (no window). Output goes to
  <repo>\.tmp\logs\detached-<job>.log; when the run ends a marker file
  <repo>\.tmp\done\<job>.marker is written containing `exit <code>` (the run is complete only if
  it says `exit 0`). <job> is the phase, plus -Models for Subset only (Smoke and Full always run every model). Re-running the same command resumes (finished calls are never repeated); it refuses to
  start a second copy while the previous one has no marker and is still alive.
  Ends with OK (exit 0) / FAILED (exit N) for the launch itself.

.PARAMETER Phase   Smoke | Full | Subset (passed through to run-comparison.ps1).
.PARAMETER Models  claude | qwen (Subset phase only; ignored for Smoke and Full).
.PARAMETER DryRun  Print what would be launched.

.EXAMPLE
  scripts\bench\run-detached.ps1 -Phase Subset -Models qwen -DryRun
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][ValidateSet('Smoke', 'Full', 'Subset')][string]$Phase,
  [ValidateSet('claude', 'qwen')][string]$Models = 'qwen',
  [switch]$DryRun)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$subset = $Phase -eq 'Subset'
$tag = if ($subset) { "subset-$Models" } else { $Phase.ToLower() }
$modelArg = if ($subset) { " -Models $Models" } else { '' }
$log = Join-Path $repo ".tmp\logs\detached-$tag.log"
$doneDir = Join-Path $repo '.tmp\done'
$marker = Join-Path $doneDir "$tag.marker"
$pidFile = Join-Path $doneDir "$tag.pid"
New-Item -ItemType Directory -Force (Split-Path $log), $doneDir | Out-Null
$inner = "& '$repo\scripts\bench\run-comparison.ps1' -Phase $Phase$modelArg *>> '$log'; " +
         "Set-Content -Path '$marker' -Value ('exit ' + `$LASTEXITCODE)"
$cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -Command `"$inner`""
if ($DryRun) { Write-Host "DRY RUN: would launch hidden: $cmd"; Write-Host 'OK (exit 0)'; exit 0 }
if (Test-Path $pidFile) {
  $old = [int](Get-Content $pidFile)
  if ((-not (Test-Path $marker)) -and (Get-Process -Id $old -ErrorAction SilentlyContinue)) {
    Write-Host "FAILED (exit 2): $tag already running as pid $old"; exit 2 }
}
Remove-Item $marker -ErrorAction SilentlyContinue
$si = (Get-CimClass Win32_ProcessStartup | New-CimInstance -ClientOnly -Property @{ ShowWindow = [uint16]0 })
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
  CommandLine = $cmd; CurrentDirectory = $repo; ProcessStartupInformation = $si }
if ($r.ReturnValue -ne 0) { Write-Host "FAILED (exit 1): Win32_Process.Create returned $($r.ReturnValue)"; exit 1 }
Set-Content $pidFile $r.ProcessId
Write-Host "launched pid $($r.ProcessId); log $log; marker $marker"
Write-Host 'OK (exit 0)'
