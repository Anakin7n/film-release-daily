param([string]$OutputDirectory = (Join-Path $PSScriptRoot 'dist'))

$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$buildDirectory = Join-Path $projectRoot '.build'
$environment = Join-Path $buildDirectory 'venv'
$buildPython = Join-Path $environment 'Scripts/python.exe'

if (-not (Test-Path -LiteralPath $buildPython)) {
    python -m venv $environment
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

& $buildPython -m pip install -r (Join-Path $projectRoot 'requirements-build.txt')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$assetDirectory = Join-Path $projectRoot 'web'
$ocrDirectory = Join-Path $projectRoot 'ocr'
$appSource = Join-Path $projectRoot 'app.py'
$appVersion = [regex]::Match((Get-Content -LiteralPath $appSource -Raw), '(?m)^VERSION = (\d+)[ \t\r]*$').Groups[1].Value
if (-not $appVersion) { throw 'Missing application version.' }
$env:PYINSTALLER_CONFIG_DIR = Join-Path $buildDirectory 'cache'
$executableName = -join [char[]](0x53D1, 0x884C, 0x65E5, 0x62A5)
$versionResource = Join-Path $buildDirectory 'windows-version.txt'
@"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($appVersion,0,0,0), prodvers=($appVersion,0,0,0), mask=0x3f, flags=0, OS=0x4, fileType=0x1, subtype=0, date=(0,0)),
  kids=[
    StringFileInfo([
      StringTable('040904B0', [
        StringStruct('FileDescription', 'Film Release Daily ($executableName)'),
        StringStruct('ProductName', 'Film Release Daily'),
        StringStruct('FileVersion', '$appVersion.0.0.0'),
        StringStruct('InternalName', 'film-release-daily'),
        StringStruct('OriginalFilename', '$executableName.exe')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"@ | Set-Content -LiteralPath $versionResource -Encoding UTF8
& $buildPython -m PyInstaller --noconfirm --onefile --windowed --name $executableName `
    --version-file $versionResource `
    --add-data "$assetDirectory;web" --add-data "$ocrDirectory;ocr" --workpath (Join-Path $buildDirectory 'pyinstaller') `
    --specpath $buildDirectory --distpath $OutputDirectory $appSource
exit $LASTEXITCODE
