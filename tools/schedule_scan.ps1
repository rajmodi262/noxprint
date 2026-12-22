# Preview by default. Use -Install only after checking the printed paths and time.
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)][string]$Folder,
    [string]$Exe = (Join-Path $PSScriptRoot 'NOxPrint.exe'),
    [ValidatePattern('^([01]\d|2[0-3]):[0-5]\d$')][string]$At = '07:00',
    [ValidatePattern('^[a-zA-Z0-9 _-]{1,64}$')][string]$Name = 'NOxPrint daily scan',
    [switch]$Install
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Exe -PathType Leaf)) { throw "Specify -Exe with the location of NOxPrint.exe." }
if (-not (Test-Path -LiteralPath $Folder -PathType Container)) { throw "Choose an existing recording folder." }
$app = (Get-Item -LiteralPath $Exe).FullName
$source = (Get-Item -LiteralPath $Folder).FullName
if ((Split-Path -Leaf $app) -ne 'NOxPrint.exe') { throw 'Expected NOxPrint.exe.' }
$arguments = '--scan "' + $source.TrimEnd('\') + '\."'
Write-Output "Daily at $At local time while signed in. Task name $Name"
Write-Output "$app $arguments"
if (-not $Install) { Write-Output 'Preview only. No scheduled task created.'; return }
if ($PSCmdlet.ShouldProcess($Name, 'Register daily scan for current user')) {
    $when = [datetime]::ParseExact($At, 'HH:mm', [cultureinfo]::InvariantCulture)
    $who = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal = New-ScheduledTaskPrincipal -UserId $who -LogonType Interactive -RunLevel Limited
    $action = New-ScheduledTaskAction -Execute $app -Argument $arguments -WorkingDirectory (Split-Path -Parent $app)
    $trigger = New-ScheduledTaskTrigger -Daily -At $when
    $settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable
    Register-ScheduledTask -TaskName $Name -Principal $principal -Trigger $trigger -Action $action -Settings $settings -ErrorAction Stop
}
