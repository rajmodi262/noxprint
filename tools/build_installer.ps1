param([string]$Release = '3.0.3')
$ErrorActionPreference = 'Stop'
if ($Release -ne '3.0.3') { throw 'Update the embedded version in Setup.cs before building a different release.' }
$root = Split-Path $PSScriptRoot
$folder = Join-Path $root "dist\$Release"
$zip = Join-Path $folder "NOxPrint-$Release-Windows.zip"
$output = Join-Path $folder "NOxPrint-$Release-Setup.exe"
if (Test-Path -LiteralPath $output) { throw 'Installer already exists.' }
if (-not (Test-Path -LiteralPath $zip -PathType Leaf)) { throw 'Build and verify the Windows ZIP first.' }
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:x64 /optimize+ "/out:$output" "/resource:$zip,distribution" "/win32icon:$root\src\noxprint\noxprint.ico" /reference:System.IO.Compression.dll /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:Microsoft.CSharp.dll "$PSScriptRoot\Setup.cs"
if ($LASTEXITCODE -ne 0) { throw 'Compilation failed.' }
$test = Start-Process -FilePath $output -ArgumentList '--verify' -WindowStyle Hidden -PassThru -Wait
if ($test.ExitCode -ne 0) { throw 'Extraction self-test failed.' }
Write-Output "Verified $output"
