$ErrorActionPreference = 'Stop'
$destination = Join-Path $PSScriptRoot 'apps\career-agent\tools'
New-Item -ItemType Directory -Path $destination -Force | Out-Null
$binary = Join-Path $destination 'cloudflared.exe'
$expected = '341deda3db5ec498a0482254d6c38c0b7cf01a30c37bb5dd95d2216d08955e35'
if ((Test-Path -LiteralPath $binary) -and ((Get-FileHash -LiteralPath $binary -Algorithm SHA256).Hash.ToLowerInvariant() -eq $expected)) {
    Write-Output 'Verified relay client is already installed.'
    exit 0
}
$download = Join-Path $destination 'cloudflared.download'
Invoke-WebRequest -Uri 'https://github.com/cloudflare/cloudflared/releases/download/2026.11.1/cloudflared-windows-amd64.exe' -OutFile $download -UseBasicParsing
if ((Get-FileHash -LiteralPath $download -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected) {
    throw 'Checksum mismatch. The downloaded client will not be installed or run.'
}
Move-Item -LiteralPath $download -Destination $binary -Force
Write-Output 'Verified Cloudflare relay client installed. Open Phone access in Waypoint to start a temporary HTTPS link.'
