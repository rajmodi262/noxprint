# Puts start buttons for both Power BI reports on the desktop: the eight pages to present and the 17 pages with all details.
param([string]$Folder = [Environment]::GetFolderPath('Desktop'))
$bi = Join-Path (Split-Path $PSScriptRoot) 'powerbi'
$app = "$env:LOCALAPPDATA\Microsoft\WindowsApps\PBIDesktopStore.exe", "$env:ProgramFiles\Microsoft Power BI Desktop\bin\PBIDesktop.exe" | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $app) { throw 'Install Power BI Desktop first.' }
$reports = [ordered]@{ 'NOxPrint Power BI' = 'NOxPrint dashboard.pbip'; 'NOxPrint Power BI (17 pages)' = 'NOxPrint.pbip' }
foreach ($name in $reports.Keys) {
    $link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $Folder "$name.lnk"))
    $link.TargetPath = $app
    $link.Arguments = "`"$(Join-Path $bi $reports[$name])`""
    $link.WorkingDirectory = $bi
    $link.IconLocation = Join-Path $bi 'report.ico'
    $link.Description = 'Open the NOxPrint report in Power BI'
    $link.Save()
    "Saved: $($link.FullName)"
}
