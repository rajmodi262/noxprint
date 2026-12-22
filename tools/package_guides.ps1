# Add the walkthrough, sample handoff and model verification files to a new application build.
param([Parameter(Mandatory)][string]$Destination)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
if (-not (Test-Path -LiteralPath (Join-Path $Destination 'NOxPrint.exe'))) { throw 'Expected the built application directory.' }
foreach ($part in @('docs','matlab')) {
    New-Item -ItemType Directory -Path (Join-Path $Destination $part) | Out-Null
}
foreach ($name in @('STUDIO_3.md','RELEASE_3_PLAN.md','WORKBENCH.md','REFERENCE.md','PRIOR_WORK.md','PRODUCT_PLAN.md','VERSION_1_4.md')) {
    Copy-Item -LiteralPath "$root\docs\$name" -Destination "$Destination\docs"
}
$guide = Get-Content -Raw -LiteralPath "$root\docs\START-HERE.html" -Encoding UTF8
$guide.Replace('../film/','').Replace('../src/noxprint/atlas/','_internal/noxprint/atlas/') | Set-Content -LiteralPath "$Destination\START-HERE.html" -Encoding UTF8
Copy-Item -LiteralPath "$root\docs\Engine-B-handoff.html" -Destination $Destination
Copy-Item -LiteralPath "$root\film\NOxPrint-3.0.mp4" -Destination $Destination
New-Item -ItemType Directory -Path (Join-Path $Destination 'pictures') | Out-Null
Copy-Item -LiteralPath "$root\docs\pictures\studio3.png" -Destination "$Destination\pictures"
Copy-Item -LiteralPath "$root\tools\schedule_scan.ps1" -Destination $Destination
Copy-Item -LiteralPath "$root\LICENSE" -Destination $Destination
Get-ChildItem -LiteralPath "$root\matlab" -File | Where-Object { $_.Extension -in '.m','.csv','.md','.jpg' } | Copy-Item -Destination "$Destination\matlab"
New-Item -ItemType Directory -Path (Join-Path $Destination 'samples') | Out-Null
Copy-Item -LiteralPath "$root\samples\example.csv" -Destination "$Destination\samples"
