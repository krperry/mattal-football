# Compiles the game and builds the installer into the dist folder.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$iscc = "C:\tools\Inno Setup 6\ISCC.exe"
$version = (Select-String -Path pyproject.toml -Pattern '^version = "(.+)"').Matches[0].Groups[1].Value

uv run --group build pyinstaller --noconfirm --clean --windowed --log-level WARN `
    --name LEDFootball --specpath build --collect-all accessible_output2 `
    --add-data "$PSScriptRoot\assets;assets" main.py
if ($LASTEXITCODE) { throw "PyInstaller failed" }

$report = Join-Path $PSScriptRoot "build\self-test.txt"
$test = Start-Process dist\LEDFootball\LEDFootball.exe -Wait -PassThru `
    -ArgumentList "--self-test", "`"$report`""
Get-Content $report
if ($test.ExitCode) { throw "The compiled game failed its self-test" }

& $iscc /Qp "/DAppVersion=$version" installer.iss
if ($LASTEXITCODE) { throw "Inno Setup failed" }

# Keep only the installer just made, so an old one cannot be shared by mistake.
$installer = Get-Item "dist\LEDFootballSetup-$version.exe"
Get-ChildItem dist -Filter "LEDFootballSetup-*.exe" |
    Where-Object Name -ne $installer.Name | Remove-Item
$installer | Select-Object FullName, Length
