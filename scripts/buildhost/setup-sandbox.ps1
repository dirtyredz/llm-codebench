<#
.SYNOPSIS
  Creates (idempotently) the Linux Docker scoring sandbox on buildhost: dedicated WSL2 distro, Docker Engine, image.

.DESCRIPTION
  Everything lives in G:\llm-codebench-ci on buildhost. Steps, each safe to re-run:
    1. stage remote/* and sandbox/Dockerfile to G:\llm-codebench-ci\bin
    2. import the dedicated WSL2 distro "codebench" from the official Ubuntu 22.04 rootfs (SHA256 verified)
    3. install Docker Engine in it (systemd off; dockerd runs only while a cb-session wrapper call is active)
    4. build the scoring image codebench-evalplus:1 from the digest-pinned ganler/evalplus base
    5. self-test: isolation probes and EvalPlus scoring of canonical vs wrong solutions (-Full adds all 164)
  The owner's personal "Ubuntu" distro is never touched. No reboot, no Docker Desktop, no machine PATH change.

.PARAMETER DryRun
  Probe buildhost read-only and print what would change.
.PARAMETER Full
  Also score all 164 canonical solutions in the self-test.
.PARAMETER SkipSelfTest
  Stop after the image build.
.PARAMETER Polyglot
  Also build the Aider Polyglot scoring image codebench-polyglot:1 from polyglot/Dockerfile (network at
  build time only). Its per-language known-pass/known-fail check is the sandbox test
  (CODEBENCH_SANDBOX=1 uv run pytest -m sandbox tests/test_sandbox.py).

.EXAMPLE
  scripts\buildhost\setup-sandbox.ps1 -DryRun
  scripts\buildhost\setup-sandbox.ps1 -Full
#>
[CmdletBinding()]
param([switch]$DryRun, [switch]$Full, [switch]$SkipSelfTest, [switch]$Polyglot)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'buildhost-common.ps1')
Initialize-BuildhostRun 'buildhost-setup-sandbox' $DryRun.IsPresent
$started = Get-Date

if ((Invoke-buildhost 'hostname') -ne 0) { Complete-BuildhostRun 2 'buildhost not reachable over ssh (ssh buildhost)' }

Write-Log 'probe: current WSL distros on buildhost (read-only)'
Invoke-buildhost 'wsl -l -v' | Out-Null

Write-Log 'step 1/5: stage scripts'
if ((Sync-BuildhostBin) -ne 0) { Complete-BuildhostRun 3 'staging scripts failed' }

Write-Log 'step 2/5: dedicated distro "codebench"'
if ((Invoke-buildhost "powershell -NoProfile -ExecutionPolicy Bypass -File $($script:BuildhostRoot)\bin\setup-distro.ps1" -Mutating) -ne 0) {
  Complete-BuildhostRun 4 'distro creation failed'
}

Write-Log 'step 3/5: Docker Engine in the distro'
if ((Invoke-BuildhostWsl 'cb-distro-setup.sh' '' -Name 'distro-setup') -ne 0) { Complete-BuildhostRun 5 'docker install failed' }
if (-not $DryRun) { Invoke-buildhost 'wsl --terminate codebench' | Out-Null }   # applies /etc/wsl.conf (systemd off)

Write-Log 'step 4/5: scoring image'
if ((Invoke-BuildhostWsl 'cb-image.sh' '' -Session -Name 'image' -TimeoutSec 1800) -ne 0) { Complete-BuildhostRun 6 'image build failed' }

if ($Polyglot) {
  Write-Log 'step 4b/5: polyglot scoring image'
  if ((Invoke-BuildhostWsl 'cb-polyglot-image.sh' '' -Session -Name 'polyglot-image' -TimeoutSec 5400) -ne 0) { Complete-BuildhostRun 6 'polyglot image build failed' }
}

if ($SkipSelfTest) {
  Write-Log 'step 5/5 skipped (-SkipSelfTest)'
} else {
  Write-Log 'step 5/5: self-test'
  $selftestArgs = if ($Full) { 'full' } else { '' }
  if ((Invoke-BuildhostWsl 'cb-selftest.sh' $selftestArgs -Session -Name 'selftest' -TimeoutSec 3000) -ne 0) {
    Complete-BuildhostRun 7 'self-test failed (see log above and G:\llm-codebench-ci\logs on buildhost)'
  }
}

Write-Log ('setup finished in {0:n0} s' -f ((Get-Date) - $started).TotalSeconds)
Complete-BuildhostRun 0
