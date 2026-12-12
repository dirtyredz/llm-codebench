<#
.SYNOPSIS
  Scores an EvalPlus samples file inside the buildhost Docker sandbox and copies the evaluator output back.

.DESCRIPTION
  Copies <RunDir>\samples.jsonl (and dataset-override.jsonl when present) to
  G:\llm-codebench-ci\runs\<run-id>\in on buildhost, runs the unchanged `evalplus.evaluate --dataset humaneval
  --parallel <n>` in the sandbox container (no network, non-root, read-only root fs, all caps dropped,
  no-new-privileges, 128 pids, 4 GiB, 2 CPUs, tmpfs /tmp, input mounted read-only, one writable output dir),
  then copies the results to <RunDir>\eval\ (eval_results.json, samples_eval_results.json, evaluator.log,
  exit-code). With a dataset-override.jsonl the container gets HUMANEVAL_OVERRIDE_PATH pointing at it.
  Exit 0 means the evaluator ran and produced results; non-zero is an infrastructure failure
  (a timeout is exit 8).

.PARAMETER RunDir
  Local directory containing samples.jsonl [and optional dataset-override.jsonl].
.PARAMETER Dataset
  "humaneval", or "polyglot": RunDir is a polyglot batch dir holding batch.tar (index.tsv + cands/);
  each candidate is graded in its own container by cb-polyglot-score.sh and <RunDir>\eval\ gets
  results/<key>.json, logs/<key>.log and image-id. Partial results are copied back even on failure.
.PARAMETER Parallel
  Evaluator worker processes (default 1); polyglot: concurrent candidate containers.
.PARAMETER TimeoutSec
  Outer timeout for the container run (default 1800).
.PARAMETER DryRun
  Validate inputs and print the steps without touching buildhost.

.EXAMPLE
  scripts\buildhost\score-remote.ps1 -RunDir artifacts\run1 -Dataset humaneval
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$RunDir,
  [ValidateSet('humaneval', 'polyglot')][string]$Dataset = 'humaneval',
  [ValidateRange(1, 8)][int]$Parallel = 1,
  [int]$TimeoutSec = 1800,
  [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'buildhost-common.ps1')
Initialize-BuildhostRun 'buildhost-score-remote' $DryRun.IsPresent

$RunDir = (Resolve-Path -LiteralPath $RunDir).Path
if ($Dataset -eq 'polyglot') {
  $batch = Join-Path $RunDir 'batch.tar'
  if (-not (Test-Path -LiteralPath $batch)) { Complete-BuildhostRun 2 "missing $batch" }
  $runId = '{0}-{1}' -f ((Split-Path -Leaf $RunDir) -replace '[^A-Za-z0-9_-]', '_'), (Get-Date -Format 'yyyyMMddHHmmss')
  $remoteRunFwd = "$($script:BuildhostRootFwd)/runs/$runId"
  Write-Log "polyglot batch, run id: $runId"
  if ((Invoke-buildhost 'hostname') -ne 0) { Complete-BuildhostRun 3 'buildhost not reachable over ssh (ssh buildhost)' }
  if ((Sync-BuildhostBin) -ne 0) { Complete-BuildhostRun 3 'staging scripts failed' }
  if ((Invoke-buildhost "New-Item -ItemType Directory -Force $($script:BuildhostRoot)\runs\$runId\in | Out-Null" -Mutating) -ne 0) { Complete-BuildhostRun 3 'cannot create remote run dir' }
  if ((Send-ToBuildhost @($batch) "$remoteRunFwd/in/") -ne 0) { Complete-BuildhostRun 3 'copy to buildhost failed' }
  $code = Invoke-BuildhostWsl 'cb-polyglot-score.sh' "$runId,180,$Parallel" -Session -Name "polyglot-$runId" -TimeoutSec $TimeoutSec
  if ($DryRun) { Complete-BuildhostRun 0 }
  $evalDir = Join-Path $RunDir 'eval'
  if (Test-Path -LiteralPath $evalDir) { Remove-Item -LiteralPath $evalDir -Recurse -Force }
  if ((Receive-FromBuildhost "$remoteRunFwd/eval" $RunDir) -ne 0) { Complete-BuildhostRun 10 'copying results back failed' }
  $n = @(Get-ChildItem (Join-Path $evalDir 'results') -Filter *.json -ErrorAction SilentlyContinue).Count
  Write-Log "polyglot results copied back: $n candidate verdict files in $evalDir"
  if ($code -eq 124) { Complete-BuildhostRun 8 "scoring timed out after $TimeoutSec s" }
  if ($code -ne 0) { Complete-BuildhostRun 9 "polyglot scoring incomplete (exit $code); see G:\llm-codebench-ci\logs on buildhost" }
  Complete-BuildhostRun 0
}
$samples = Join-Path $RunDir 'samples.jsonl'
$override = Join-Path $RunDir 'dataset-override.jsonl'
if (-not (Test-Path -LiteralPath $samples)) { Complete-BuildhostRun 2 "missing $samples" }
$files = @($samples)
if (Test-Path -LiteralPath $override) { $files += $override; Write-Log 'dataset-override.jsonl found: HUMANEVAL_OVERRIDE_PATH will be set' }

$runId = '{0}-{1}' -f ((Split-Path -Leaf $RunDir) -replace '[^A-Za-z0-9_-]', '_'), (Get-Date -Format 'yyyyMMddHHmmss')
$remoteRun = "$($script:BuildhostRoot)\runs\$runId"
$remoteRunFwd = "$($script:BuildhostRootFwd)/runs/$runId"
Write-Log "run id: $runId"

if ((Invoke-buildhost 'hostname') -ne 0) { Complete-BuildhostRun 3 'buildhost not reachable over ssh (ssh buildhost)' }
if ((Sync-BuildhostBin) -ne 0) { Complete-BuildhostRun 3 'staging scripts failed' }
if ((Invoke-buildhost "New-Item -ItemType Directory -Force $remoteRun\in | Out-Null" -Mutating) -ne 0) { Complete-BuildhostRun 3 'cannot create remote run dir' }
if ((Send-ToBuildhost $files "$remoteRunFwd/in/") -ne 0) { Complete-BuildhostRun 3 'copy to buildhost failed' }

$code = Invoke-BuildhostWsl 'cb-score.sh' "$runId,$TimeoutSec,$Parallel" -Session -Name "score-$runId" -TimeoutSec ($TimeoutSec + 120)
if ($code -eq 124) { Complete-BuildhostRun 8 "scoring timed out after $TimeoutSec s" }
if ($code -ne 0) { Complete-BuildhostRun 9 "scoring infrastructure failure (exit $code); see G:\llm-codebench-ci\logs on buildhost" }

if ($DryRun) { Complete-BuildhostRun 0 }
$evalDir = Join-Path $RunDir 'eval'
if (Test-Path -LiteralPath $evalDir) { Remove-Item -LiteralPath $evalDir -Recurse -Force }
if ((Receive-FromBuildhost "$remoteRunFwd/eval" $RunDir) -ne 0) { Complete-BuildhostRun 10 'copying results back failed' }

$resultsPath = Join-Path $evalDir 'eval_results.json'
if (-not (Test-Path -LiteralPath $resultsPath)) { Complete-BuildhostRun 11 'no eval_results.json after scoring' }
$ev = (Get-Content -LiteralPath $resultsPath -Raw | ConvertFrom-Json).eval
$tasks = @($ev.PSObject.Properties)
$base = @($tasks | Where-Object { $_.Value[0].base_status -eq 'pass' }).Count
$plus = @($tasks | Where-Object { $_.Value[0].plus_status -eq 'pass' }).Count
Write-Log ("scored {0} tasks: base pass {1}, plus pass {2}; results in {3}" -f $tasks.Count, $base, $plus, $evalDir)
Complete-BuildhostRun 0
