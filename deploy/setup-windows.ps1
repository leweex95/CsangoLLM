param(
    [string]$Destination = "artifacts/f05-runtime",
    [switch]$DownloadFallback
)

$ErrorActionPreference = 'Stop'
if (-not [Environment]::Is64BitOperatingSystem) { throw 'Windows x64 is required.' }
New-Item -ItemType Directory -Force -Path $Destination | Out-Null
$root = (Resolve-Path -LiteralPath $Destination).Path

function Get-VerifiedFile([string]$Url, [string]$Name, [string]$Sha256) {
    $target = Join-Path $root $Name
    if (Test-Path -LiteralPath $target) {
        if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -eq $Sha256) { return }
        throw "Existing file has an unexpected checksum: $target"
    }
    $partial = "$target.partial"
    & curl.exe --fail --location --silent --show-error --retry 1 --output $partial $Url
    if ($LASTEXITCODE -ne 0) { throw "Download failed for $Name" }
    if ((Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash -ne $Sha256) {
        throw "Checksum mismatch for $Name; partial file retained for inspection."
    }
    Move-Item -LiteralPath $partial -Destination $target
}

$runtime = 'llama-b13638-bin-win-cpu-x64.zip'
Get-VerifiedFile "https://github.com/ggml-org/llama.cpp/releases/download/b13638/$runtime" `
    $runtime 'a95433848762a7c73f20f34df741c4b537e4b4b64b7807c09fd927f0ff731079'
$runtimeDir = Join-Path $root 'llama-b13638'
if (-not (Test-Path -LiteralPath $runtimeDir)) {
    Expand-Archive -LiteralPath (Join-Path $root $runtime) -DestinationPath $runtimeDir
}
$primary = 'Qwen3-4B-Instruct-2507-Q4_K_M.gguf'
Get-VerifiedFile "https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/$primary" `
    $primary '3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597'
if ($DownloadFallback) {
    $fallback = 'Qwen3-1.7B-Q4_K_M.gguf'
    Get-VerifiedFile "https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF/resolve/daeb8e2d528a760970442092f6bf1e55c3b659eb/$fallback" `
        $fallback 'd2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5'
}
Get-ChildItem -LiteralPath $runtimeDir -Recurse -Filter 'llama-server.exe' | Select-Object -ExpandProperty FullName
