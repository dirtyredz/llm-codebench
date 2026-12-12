<#
.SYNOPSIS
  Removes the buildhost scoring sandbox: the "codebench" WSL2 distro (with its Docker images) and G:\llm-codebench-ci.

.DESCRIPTION
  Unregisters only the distro named exactly "codebench" and deletes only G:\llm-codebench-ci. Nothing else
  (other distros, Plex, E:\, CI folders) is touched. Safe to re-run.

.PARAMETER DryRun
  Print what would be removed.
.PARAMETER KeepDownloads
  Keep G:\llm-codebench-ci\downloads (the Ubuntu rootfs, ~340 MB) so a re-setup skips the download.
#>
[CmdletBinding()]
param([switch]$DryRun, [switch]$KeepDownloads)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'buildhost-common.ps1')
Initialize-BuildhostRun 'buildhost-teardown-sandbox' $DryRun.IsPresent

if ((Invoke-buildhost 'hostname') -ne 0) { Complete-BuildhostRun 2 'buildhost not reachable over ssh (ssh buildhost)' }
Invoke-buildhost 'wsl -l -v' | Out-Null
$cmd = 'wsl --unregister codebench; ' +
  'if (Test-Path G:\llm-codebench-ci) { Get-ChildItem G:\llm-codebench-ci -Force | ' +
  $(if ($KeepDownloads) { "Where-Object { `$_.Name -ne 'downloads' } | " } else { '' }) +
  'Remove-Item -Recurse -Force }; ' +
  $(if ($KeepDownloads) { '' } else { 'Remove-Item G:\llm-codebench-ci -Force -ErrorAction SilentlyContinue; ' }) +
  'wsl -l -v'
if ((Invoke-buildhost $cmd -Mutating) -ne 0) { Complete-BuildhostRun 3 'teardown command failed' }
Complete-BuildhostRun 0
