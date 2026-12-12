<#
.SYNOPSIS
  Runs the three-model comparison: Sonnet, then Opus, then qwen; HumanEval+ and Aider Polyglot each.

.DESCRIPTION
  One job at a time, in order. Claude runs use `claude -p` on the subscription (claude-cli, effort
  medium; paid-API variables are stripped by the harness) and run at BelowNormal priority. qwen runs
  use the local thinking profile (gpubox is never restarted or reconfigured from here).
  Per model: `codebench generate` + `score` + `report` (HumanEval+), `codebench polyglot` + `report`;
  then `codebench compare` for both benchmarks (Opus vs Sonnet first: the primary contrast).
  Re-running the same phase resumes every run (fresh run ids per phase; completed calls are never
  repeated). Logs to <repo>\.tmp\logs and ends with OK (exit 0) / FAILED (exit N).

.PARAMETER Phase
  Smoke (10 Polyglot exercises, 10 HumanEval+ tasks, 2 samples) or Full (225 / 164, 5 samples).
.PARAMETER DryRun
  Print every command without running anything.

.EXAMPLE
  scripts\bench\run-comparison.ps1 -Phase Smoke -DryRun
#>
[CmdletBinding()]
param([Parameter(Mandatory)][ValidateSet('Smoke', 'Full')][string]$Phase, [switch]$DryRun)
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

# Runs `uv run codebench <args>` from the repo root; Claude jobs at BelowNormal priority.
function Invoke-Codebench([string[]]$CbArgs, [switch]$Low) {
  Write-Log ("> uv run codebench {0}{1}" -f ($CbArgs -join ' '), $(if ($Low) { '  [BelowNormal]' } else { '' }))
  if ($DryRun) { return 0 }
  $p = Start-Process uv -ArgumentList (@('run', 'codebench') + $CbArgs) -WorkingDirectory $repo -NoNewWindow -PassThru
  if ($Low) { try { $p.PriorityClass = 'BelowNormal' } catch { Write-Log "could not lower priority: $_" } }
  $null = $p.Handle  # cache the handle, else ExitCode can read $null after WaitForExit and a failure became exit 0
  $p.WaitForExit()
  if ($null -eq $p.ExitCode) { return 1 }
  return [int]$p.ExitCode
}

$suite = $Phase.ToLower()
$samples = if ($Phase -eq 'Smoke') { '2' } else { '5' }
$models = @(
  @{ Name = 'sonnet'; Args = @('--provider', 'claude-cli', '--model', 'claude-sonnet-5-5', '--effort', 'medium'); Low = $true },
  @{ Name = 'opus';   Args = @('--provider', 'claude-cli', '--model', 'claude-opus-5-5', '--effort', 'medium'); Low = $true },
  @{ Name = 'qwen';   Args = @('--provider', 'local', '--thinking'); Low = $false }
)
if ($DryRun) { Write-Log 'DRY RUN: commands are printed, nothing runs' }

foreach ($m in $models) {
  $he = "cmp-$suite-$($m.Name)-humaneval"
  $pg = "cmp-$suite-$($m.Name)-polyglot"
  $steps = @(
    @{ A = @('generate', '--suite', $suite, '--samples', $samples, '--run-id', $he) + $m.Args; Low = $m.Low },
    @{ A = @('score', "artifacts/$he"); Low = $false },
    @{ A = @('report', "artifacts/$he"); Low = $false },
    @{ A = @('polyglot', '--suite', $suite, '--samples', $samples, '--run-id', $pg) + $m.Args; Low = $m.Low },
    @{ A = @('report', "artifacts/$pg"); Low = $false }
  )
  foreach ($s in $steps) {
    $code = Invoke-Codebench $s.A -Low:$s.Low
    if ($code -ne 0) { Complete $code "$($m.Name): codebench $($s.A[0]) failed (re-run this phase to resume)" }
  }
}
foreach ($b in 'humaneval', 'polyglot') {
  $dirs = @('opus', 'sonnet', 'qwen') | ForEach-Object { "artifacts/cmp-$suite-$_-$b" }
  $code = Invoke-Codebench (@('compare') + $dirs + @('--out', "artifacts/cmp-$suite-$b-comparison.md"))
  if ($code -ne 0) { Complete $code "compare $b failed" }
}
Complete 0
