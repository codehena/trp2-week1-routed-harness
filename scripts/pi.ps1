# Run Pi in its container. Only ./sandbox is mounted (never the home folder).
# Keys come from the gitignored .env via --env-file; this script never reads or prints them.
# Usage: .\scripts\pi.ps1 [pi arguments...]
$root = Split-Path -Parent $PSScriptRoot
$sandbox = Join-Path $root "sandbox"
New-Item -ItemType Directory -Force $sandbox | Out-Null

$envArgs = @()
$envFile = Join-Path $root ".env"
if (Test-Path $envFile) { $envArgs = @("--env-file", $envFile) }

docker run --rm -it @envArgs -v "${sandbox}:/work" trp2-pi:1.8.0 @args
