# Compiles the game and builds the installer into the dist folder.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$iscc = "C:\tools\Inno Setup 6\ISCC.exe"
$version = (Select-String -Path pyproject.toml -Pattern '^version = "(.+)"').Matches[0].Groups[1].Value

uv run --group build pyinstaller --noconfirm --clean --windowed --log-level WARN `
    --name LEDFootball --specpath build --collect-all accessible_output2 `
    --add-data "$PSScriptRoot\assets;assets" main.py
if ($LASTEXITCODE) { throw "PyInstaller failed" }

# Ship the licenses of the libraries inside the game.
$licenses = "dist\LEDFootball\licenses"
$packages = ".venv\Lib\site-packages"
New-Item -ItemType Directory -Force $licenses | Out-Null
$python = uv run python -c "import sys; print(sys.base_prefix)" | Select-Object -Last 1
Copy-Item "$python\LICENSE.txt" "$licenses\Python.txt"
Copy-Item "$packages\pygame\docs\generated\LGPL.txt" "$licenses\pygame-ce.txt"
foreach ($name in "accessible_output2", "libloader", "platform_utils", "numpy", "pywin32", "pyinstaller") {
    $found = Get-Item "$packages\$name-*.dist-info" | Get-ChildItem -Recurse -File |
        Where-Object Name -match "^(license|copying)"
    if (-not $found) { throw "No license found for $name" }
    $found | Get-Content | Set-Content "$licenses\$name.txt"
}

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
