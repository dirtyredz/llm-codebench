# Runs ON buildhost (staged into G:\llm-codebench-ci\bin). Runs one script inside the codebench distro as root,
# optionally under cb-session (dockerd for the duration), after the shared-box resource gate.
# Output goes to a log under G:\llm-codebench-ci\logs and is echoed back; exits with the script's exit code
# (124 = outer timeout, 75 = resource gate never cleared).
param(
  [Parameter(Mandatory)][string]$Script,      # path inside the distro, e.g. /mnt/g/llm-codebench-ci/bin/cb-score.sh
  [string]$ScriptArgs = '',                   # comma-separated, no spaces
  [switch]$Session,
  [string]$Name = 'run',
  [int]$TimeoutSec = 1800
)
$ErrorActionPreference = 'Stop'
$root = 'G:\llm-codebench-ci'
New-Item -ItemType Directory -Force "$root\logs" | Out-Null

function Test-Gate {
  $os = Get-CimInstance Win32_OperatingSystem
  $freeGb = [math]::Round($os.FreePhysicalMemory / 1MB, 1)
  $cpu = (Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average
  Write-Output "gate: free RAM $freeGb GB, CPU $cpu %"
  return ($freeGb -ge 8 -and $cpu -lt 50)
}
$ok = $false
for ($i = 0; $i -lt 20 -and -not $ok; $i++) {
  $ok = [bool](Test-Gate | Select-Object -Last 1)
  if (-not $ok) { [System.Threading.Thread]::Sleep(30000) }
}
if (-not $ok) { Write-Output 'gate: RAM/CPU never cleared (needs >= 8 GB free and CPU < 50 %)'; exit 75 }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$out = "$root\logs\$Name-$stamp.out.log"
$err = "$root\logs\$Name-$stamp.err.log"
$wslArgs = @('-d', 'codebench', '-u', 'root', '--')
if ($Session) { $wslArgs += 'cb-session' }
$wslArgs += @('bash', $Script)
if ($ScriptArgs) { $wslArgs += ($ScriptArgs -split ',') }

$p = Start-Process wsl.exe -ArgumentList $wslArgs -PassThru -NoNewWindow -RedirectStandardOutput $out -RedirectStandardError $err
$null = $p.Handle
foreach ($proc in @($p) + @(Get-Process -Name 'vmmem*' -ErrorAction SilentlyContinue)) {
  try { $proc.PriorityClass = 'BelowNormal' } catch { }
}
$code = 0
if (-not $p.WaitForExit($TimeoutSec * 1000)) {
  Write-Output "timeout after $TimeoutSec s, terminating distro"
  try { $p.Kill() } catch { }
  & wsl.exe --terminate codebench | Out-Null
  $code = 124
} else {
  $p.WaitForExit()
  $code = $p.ExitCode
}
foreach ($f in $out, $err) {
  if (Test-Path $f) { (Get-Content $f -Raw) -replace "`0", '' | Write-Output }
}
Write-Output "log: $out"
exit $code
