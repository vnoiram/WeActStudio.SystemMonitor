# Build with Windows PowerShell 5.1+ on Windows x64. All dependencies go in a temporary directory.
param([string]$RuntimeArchive, [string]$Output, [string]$SourceArchive)
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
if (!$Output) { $Output = Join-Path $repo 'dist\WADFS-35-NowPlaying-Windows-x64.zip' }
$Output = [IO.Path]::GetFullPath($Output)
$work = Join-Path ([IO.Path]::GetTempPath()) ("wadfs-build-" + [Guid]::NewGuid())
New-Item -ItemType Directory $work | Out-Null
try {
    if (!$RuntimeArchive) {
        $RuntimeArchive = Join-Path $work 'cpython.tar.gz'
        $url = 'https://github.com/astral-sh/python-build-standalone/releases/download/20261124/cpython-3.12.16%2B20261124-x86_64-pc-windows-msvc-install_only.tar.gz'
        Invoke-WebRequest -UseBasicParsing $url -OutFile $RuntimeArchive
    }
    if ((Get-FileHash $RuntimeArchive).Hash -ne '8152ff5b6c6c044ddbbaa3531dda59cb9ce5bd6cb670d4c9ac2e3ab91afa8778') {
        throw 'CPython archive SHA-256 mismatch'
    }
    & tar.exe -xzf $RuntimeArchive -C $work
    if ($LASTEXITCODE) { throw 'CPython extraction failed' }
    $python = Join-Path $work 'python\python.exe'
    & $python -I -m pip --isolated install --disable-pip-version-check --no-warn-script-location --no-compile -r "$PSScriptRoot\requirements-windows.txt"
    if ($LASTEXITCODE) { throw 'Dependency installation failed' }
    & $python -I -m pip check
    if ($LASTEXITCODE) { throw 'Dependency validation failed' }
    $bundleArgs = @($work, $Output)
    if ($SourceArchive) { $bundleArgs += (Resolve-Path -LiteralPath $SourceArchive).ProviderPath }
    & $python -I "$PSScriptRoot\bundle.py" @bundleArgs
    if ($LASTEXITCODE) { throw 'Application build failed' }
} finally {
    Remove-Item -LiteralPath $work -Recurse -Force
}
