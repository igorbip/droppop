param(
    [string]$Python = 'python',
    [string]$OutputDirectory = (Join-Path $PSScriptRoot 'dist'),
    [string]$BuildDirectory = (Join-Path $PSScriptRoot 'build')
)

$ErrorActionPreference = 'Stop'
$pythonExe = (Get-Command $Python -CommandType Application -ErrorAction Stop).Source
$output = [IO.Path]::GetFullPath($OutputDirectory)
$job = Join-Path ([IO.Path]::GetFullPath($BuildDirectory)) ([guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $job,$output -Force | Out-Null

& $pythonExe -B -c "import platform, sys; sys.exit(0 if sys.platform == 'win32' and platform.machine().upper() == 'AMD64' and sys.version_info[:2] == (3, 13) else 1)"
if ($LASTEXITCODE -ne 0) { throw 'Build Drop with 64-bit Python 3.13 for Windows.' }

$previousCache = $env:PYINSTALLER_CONFIG_DIR
$env:PYINSTALLER_CONFIG_DIR = Join-Path $job 'cache'
try {
    Push-Location -LiteralPath $PSScriptRoot
    try {
        $notices = Join-Path $job 'THIRD-PARTY-LICENSES'
        & $pythonExe -B build_licenses.py $notices
        if ($LASTEXITCODE -ne 0) { throw "Could not collect license notices ($LASTEXITCODE)." }

        $bundle = Join-Path $job 'bundle'
        $arguments = @(
            '--onefile', '--windowed', '--noconfirm', '--noupx', '--name', 'Drop',
            '--icon', "$PSScriptRoot\drop.ico",
            '--add-data', "$PSScriptRoot\desk.html;.",
            '--add-data', "$PSScriptRoot\page.html;.",
            '--add-data', "$PSScriptRoot\ui.js;.",
            '--add-data', "$PSScriptRoot\drop.ico;.",
            '--add-data', "$PSScriptRoot\LICENSE;.",
            '--add-data', "$notices;THIRD-PARTY-LICENSES",
            '--distpath', $bundle, '--workpath', (Join-Path $job 'work'), '--specpath', $job,
            'launch.py'
        )
        & $pythonExe -B -m PyInstaller @arguments
        if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed ($LASTEXITCODE)." }
    } finally {
        Pop-Location
    }
    $release = Join-Path $output 'Drop.exe'
    Copy-Item -LiteralPath (Join-Path $bundle 'Drop.exe') -Destination $release -Force
    Write-Output $release
} finally {
    $env:PYINSTALLER_CONFIG_DIR = $previousCache
}
