# Runs ON buildhost (staged into G:\llm-codebench-ci\bin). Creates the dedicated "codebench" WSL2 distro from the
# official Ubuntu 22.04 WSL rootfs if it does not exist. Never touches any other distro.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = 'G:\llm-codebench-ci'
$dl = "$root\downloads"
New-Item -ItemType Directory -Force $dl, "$root\wsl", "$root\runs", "$root\logs" | Out-Null

$existing = (& wsl.exe -l -q) -replace "`0", '' | Where-Object { $_.Trim() -ne '' } | ForEach-Object { $_.Trim() }
if ($existing -contains 'codebench') { Write-Output 'distro codebench already exists'; exit 0 }

$base = 'https://cloud-images.ubuntu.com/wsl/jammy/current'
$file = 'ubuntu-jammy-wsl-amd64-ubuntu22.04lts.rootfs.tar.gz'
$tar = "$dl\$file"
Invoke-WebRequest "$base/SHA256SUMS" -OutFile "$dl\SHA256SUMS" -UseBasicParsing
$line = Get-Content "$dl\SHA256SUMS" | Where-Object { $_ -match [regex]::Escape($file) } | Select-Object -First 1
if (-not $line) { Write-Output "no checksum line for $file"; exit 1 }
$want = ($line -split '\s+')[0].ToUpper()
if (-not ((Test-Path $tar) -and (Get-FileHash $tar -Algorithm SHA256).Hash -eq $want)) {
  Write-Output "downloading $file"
  Invoke-WebRequest "$base/$file" -OutFile $tar -UseBasicParsing
}
$got = (Get-FileHash $tar -Algorithm SHA256).Hash
if ($got -ne $want) { Write-Output "SHA256 mismatch: got $got, published $want"; exit 1 }
Write-Output "rootfs sha256 verified: $got"

& wsl.exe --import codebench "$root\wsl\codebench" $tar --version 2
if ($LASTEXITCODE -ne 0) { Write-Output "wsl --import failed ($LASTEXITCODE)"; exit 1 }
Write-Output 'distro codebench imported'

# The rootfs ships with systemd=true, which races on cold start; switch it off before anything else runs.
& wsl.exe -d codebench -u root -- sh -c "printf '[boot]\nsystemd=false\n' > /etc/wsl.conf"
& wsl.exe --terminate codebench | Out-Null
Write-Output 'systemd disabled in codebench'
