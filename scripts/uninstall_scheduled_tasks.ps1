$ErrorActionPreference = "Stop"

$TaskNamePrefix = "HargunInternshipMailer"
Get-ScheduledTask -TaskName "$TaskNamePrefix-*" -ErrorAction SilentlyContinue | ForEach-Object {
    Unregister-ScheduledTask -TaskName $_.TaskName -Confirm:$false
    Write-Host "Removed scheduled task: $($_.TaskName)"
}

