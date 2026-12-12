<#
.SYNOPSIS
  Runs the three-model comparison: Sonnet, then Opus, then qwen; HumanEval+ and Aider Polyglot each.

.DESCRIPTION
  One job at a time, in order. Claude runs use `claude -p` on the subscription (claude-cli, effort
  medium; paid-API variables are stripped by the harness) at normal priority (BelowNormal starved `claude -p`). qwen runs
  use the local thinking profile (gpubox is never restarted or reconfigured from here).
  Per model: `codebench generate` + `score` + `report` (HumanEval+), `codebench polyglot` + `report`;
  then `codebench compare` for both benchmarks (Opus vs Sonnet first: the primary contrast).
  Re-running the same phase resumes every run (fresh run ids per phase; completed calls are never
  repeated). Logs to <repo>\.tmp\logs and ends with OK (exit 0) / FAILED (exit N).

.PARAMETER Phase
  Subset (Polyglot only, the committed seeded 75-exercise stratified subset, 3 samples, run ids
  cmp-subset75-<model>-polyglot; per-model `polyglot` + `report`; a hang or failure in any call
  ends that invocation non-zero, and re-running resumes; `compare` (Opus vs Sonnet first) runs
  only once all three run dirs exist), or
  Smoke (10 Polyglot exercises, 10 HumanEval+ tasks, 2 samples) or Full (225 / 164, 5 samples).
.PARAMETER Models
  Subset only: 'claude' (Sonnet then Opus, serially) or 'qwen' (qwen only), so the two can run as
  separate invocations. Default 'claude'. Smoke and Full always run all three models.
.PARAMETER DryRun
  Print every command without running anything.

.EXAMPLE
  scripts\bench\run-comparison.ps1 -Phase Smoke -DryRun
#>
[CmdletBinding()]
param([Parameter(Mandatory)][ValidateSet('Smoke', 'Subset', 'Full')][string]$Phase,
  [ValidateSet('claude', 'qwen')][string]$Models = 'claude', [switch]$DryRun)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$logDir = Join-Path $repo '.tmp\logs'
New-Item -ItemType Directory -Force $logDir | Out-Null
$log = Join-Path $logDir ('run-comparison-{0}-{1}.log' -f $Phase.ToLower(), (Get-Date -Format 'yyyyMMdd-HHmmss'))

function Write-Log([string]$m) { $l = '{0} {1}' -f (Get-Date -Format 'HH:mm:ss'), $m; Write-Host $l; Add-Content $log $l }
function Complete([int]$code, [string]$why) {
  if ($why) { Write-Log "STOPPED: $why" }
  $final = if ($code -eq 0) { "OK (exit 0) log: $log" } else { "FAILED (exit $code) log: $log" }
  Add-Content $log $final; Write-Host $final; exit $code
}

# Runs `uv run codebench <args>` from the repo root.
function Invoke-Codebench([string[]]$CbArgs) {
  Write-Log ("> uv run codebench {0}" -f ($CbArgs -join ' '))
  if ($DryRun) { return 0 }
  $p = Start-Process uv -ArgumentList (@('run', 'codebench') + $CbArgs) -WorkingDirectory $repo -NoNewWindow -PassThru
  $null = $p.Handle  # cache the handle, else ExitCode can read $null after WaitForExit and a failure became exit 0
  $p.WaitForExit()
  if ($null -eq $p.ExitCode) { return 1 }
  return [int]$p.ExitCode
}

$subset = $Phase -eq 'Subset'
$suite = if ($subset) { 'subset75' } else { $Phase.ToLower() }
$samples = switch ($Phase) { 'Smoke' { '2' } 'Subset' { '3' } default { '5' } }
$roster = @(
  @{ Name = 'sonnet'; Args = @('--provider', 'claude-cli', '--model', 'claude-sonnet-5-5', '--effort', 'medium') },
  @{ Name = 'opus';   Args = @('--provider', 'claude-cli', '--model', 'claude-opus-5-5', '--effort', 'medium') },
  @{ Name = 'qwen';   Args = @('--provider', 'local', '--thinking') }
)
if ($subset) { $roster = @($roster | Where-Object { ($Models -eq 'qwen') -eq ($_.Name -eq 'qwen') }) }
if ($DryRun) { Write-Log 'DRY RUN: commands are printed, nothing runs' }

foreach ($m in $roster) {
  $he = "cmp-$suite-$($m.Name)-humaneval"
  $pg = "cmp-$suite-$($m.Name)-polyglot"
  $steps = @()
  if (-not $subset) {
    $steps += @(
      @{ A = @('generate', '--suite', $suite, '--samples', $samples, '--run-id', $he) + $m.Args },
      @{ A = @('score', "artifacts/$he") },
      @{ A = @('report', "artifacts/$he") }
    )
  }
  $steps += @(
    @{ A = @('polyglot', '--suite', $suite, '--samples', $samples, '--run-id', $pg) + $m.Args },
    @{ A = @('report', "artifacts/$pg") }
  )
  foreach ($s in $steps) {
    $code = Invoke-Codebench $s.A
    if ($code -ne 0) { Complete $code "$($m.Name): codebench $($s.A[0]) failed (re-run this phase to resume)" }
  }
}
$benchmarks = if ($subset) { @('polyglot') } else { @('humaneval', 'polyglot') }
foreach ($b in $benchmarks) {
  $dirs = @('opus', 'sonnet', 'qwen') | ForEach-Object { "artifacts/cmp-$suite-$_-$b" }
  $absent = @($dirs | Where-Object { -not (Test-Path (Join-Path $repo $_)) })
  if ($subset -and $absent.Count -gt 0 -and -not $DryRun) {
    Write-Log "compare $b skipped: waiting for $($absent -join ', ')"
    continue
  }
  $code = Invoke-Codebench (@('compare') + $dirs + @('--out', "artifacts/cmp-$suite-$b-comparison.md"))
  if ($code -ne 0) { Complete $code "compare $b failed" }
}
Complete 0
