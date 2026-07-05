$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Runner = Join-Path $ProjectRoot "scripts\run_mailer.ps1"
$TaskNamePrefix = "HargunInternshipMailer"
$Times = @("09:00", "12:00", "18:00", "21:00")

foreach ($Time in $Times) {
    $SafeTime = $Time.Replace(":", "")
    $TaskName = "$TaskNamePrefix-$SafeTime"
    $Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$Runner`""
    $Trigger = New-ScheduledTaskTrigger -Daily -At $Time
    $Settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 1) -MultipleInstances IgnoreNew -StartWhenAvailable
    Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "Send cautious personalized internship outreach emails and Telegram updates." -Force | Out-Null
    Write-Host "Installed scheduled task: $TaskName at $Time"
}

