# Run in a dedicated 64-bit Python 3.11 environment with requirements.txt and PyInstaller.
param([string]$Python = 'python', [string]$Release = '3.0.2')
$ErrorActionPreference = 'Stop'
if ($Release -notmatch '^\d+\.\d+([.-][a-z0-9]+)*$') { throw 'Use a version such as 3.0.2.' }
$r = Split-Path $PSScriptRoot
$t = Join-Path $r ("build\" + [guid]::NewGuid().ToString('N'))
$output = Join-Path $r "dist\$Release"
if (Test-Path -LiteralPath "$output\NOxPrint") { throw 'That build exists. Supply a new -Release name to preserve it.' }
& $Python -c "import sys,struct,PyInstaller; assert sys.version_info[:2] == (3,11) and struct.calcsize('P') == 8, 'Use 64-bit Python 3.11'"
if ($LASTEXITCODE -ne 0) { throw 'Build environment check failed.' }
New-Item -ItemType Directory -Path $t | Out-Null
& $Python -m PyInstaller --clean --windowed --name NOxPrint --exclude-module tkinter --exclude-module pytest --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick --paths "$r\src" --add-data "$r\models;models" --add-data "$r\src\noxprint\atlas;noxprint\atlas" --add-data "$r\samples;samples" --add-data "$r\src\noxprint\shaders.glsl;noxprint" --add-data "$r\src\noxprint\models3d.npz;noxprint" --add-data "$r\src\noxprint\ship3d.npz;noxprint" --add-data "$r\src\noxprint\ship_data.json;noxprint" --add-data "$r\src\noxprint\noxprint.ico;noxprint" --add-data "$r\src\noxprint\engine.png;noxprint" --icon "$r\src\noxprint\noxprint.ico" --version-file "$r\tools\version.txt" --distpath "$output" --workpath "$t" --specpath "$t" "$r\run_app.py"
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }
# Unused Qt plugins: Virtual Keyboard is GPL-only, and it alone needs Qt Quick and QML. Qt PDF is not used either.
$qt = "$output\NOxPrint\_internal\PySide6"
Remove-Item "$qt\plugins\platforminputcontexts\qtvirtualkeyboardplugin.dll", "$qt\Qt6VirtualKeyboard*.dll", "$qt\Qt6Qml*.dll", "$qt\Qt6Quick*.dll", "$qt\plugins\imageformats\qpdf.dll", "$qt\Qt6Pdf.dll" -ErrorAction SilentlyContinue
& $Python "$r\tools\licenses.py" "$output\NOxPrint\licenses"
if ($LASTEXITCODE -ne 0) { throw 'Licence notices failed.' }
Copy-Item -LiteralPath "$r\samples\example.csv" -Destination "$output\NOxPrint\example.csv"
& "$PSScriptRoot\package_guides.ps1" -Destination "$output\NOxPrint"
Write-Output "Built $output\NOxPrint\NOxPrint.exe"
