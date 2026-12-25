# Puts a start button for NOxPrint on the desktop. For the Start menu: -Folder ([Environment]::GetFolderPath('Programs'))
param([string]$Folder = [Environment]::GetFolderPath('Desktop'))
$exe = Join-Path (Split-Path $PSScriptRoot) 'dist\3.0.3\NOxPrint\NOxPrint.exe'
if (-not (Test-Path $exe)) { throw "Build the app first with tools\build_app.ps1. Missing: $exe" }
$link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $Folder 'NOxPrint.lnk'))
$link.TargetPath = $exe
$link.WorkingDirectory = Split-Path $exe
$link.Description = 'Start NOxPrint'
$link.Save()
"Saved: $($link.FullName)"
