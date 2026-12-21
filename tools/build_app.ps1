# Run in a Python 3.11 environment holding only requirements.txt and pyinstaller. Python 3.10.0 has a bug that breaks PyInstaller.
$r = Split-Path $PSScriptRoot; $t = Join-Path $env:TEMP "noxprint_build"
python -m PyInstaller --noconfirm --clean --windowed --name NOxPrint --exclude-module tkinter --exclude-module pytest --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick --paths "$r\src" --add-data "$r\models;models" --add-data "$r\samples;samples" --add-data "$r\src\noxprint\shaders.glsl;noxprint" --add-data "$r\src\noxprint\models3d.npz;noxprint" --add-data "$r\src\noxprint\ship3d.npz;noxprint" --add-data "$r\src\noxprint\ship_data.json;noxprint" --add-data "$r\src\noxprint\noxprint.ico;noxprint" --add-data "$r\src\noxprint\engine.png;noxprint" --icon "$r\src\noxprint\noxprint.ico" --version-file "$r\tools\version.txt" --distpath "$r\dist" --workpath "$t" --specpath "$t" "$r\run_app.py"
if ($LASTEXITCODE -eq 0) {
    $q = "$r\dist\NOxPrint\_internal\PySide6"   # parts that the app never loads
    Remove-Item "$q\Qt6Quick*.dll", "$q\Qt6Qml*.dll", "$q\Qt6Pdf*.dll", "$q\Qt6VirtualKeyboard*.dll", "$q\plugins\platforminputcontexts", "$q\plugins\imageformats\qpdf.dll" -Recurse -ErrorAction SilentlyContinue
    Remove-Item "$r\dist\NOxPrint\_internal\pyarrow\*.lib", "$r\dist\NOxPrint\_internal\pyarrow\*flight*", "$r\dist\NOxPrint\_internal\pyarrow\*substrait*", "$r\dist\NOxPrint\_internal\pyarrow\include" -Recurse -ErrorAction SilentlyContinue
    Copy-Item "$r\samples\example.csv" "$r\dist\NOxPrint\example.csv"
}
