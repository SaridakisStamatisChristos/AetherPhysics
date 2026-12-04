param([switch]$Base, [string]$Offline, [string]$Python = "python")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
function Check-Exit { if ($LASTEXITCODE -ne 0) { throw "Process exited $LASTEXITCODE" } }
$tag = & $Python -c 'import platform,sys; assert sys.version_info[:2] in ((3,11),(3,12)) and platform.machine().lower() in ("x86_64","amd64"); print(platform.system().lower()+"-"+str(sys.version_info.major)+"."+str(sys.version_info.minor))'
Check-Exit
$mode = if ($Base) { "base" } else { "full" }
$lock = "requirements/$tag-$mode.txt"
if (!(Test-Path $lock)) { throw "Verified lock missing: $lock" }
& $Python -m venv .venv
Check-Exit
$pipArgs = @()
if ($Offline) { $pipArgs = @("--no-index","--find-links",$Offline) }
& .\.venv\Scripts\python.exe -m pip install @pipArgs --require-hashes -r $lock
Check-Exit
& .\.venv\Scripts\python.exe -m pip install --no-deps --no-build-isolation --no-index .
Check-Exit
& .\.venv\Scripts\python.exe -m aetherphysics doctor --json
Check-Exit
