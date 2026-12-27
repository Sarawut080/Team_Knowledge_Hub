# Register Windows Task Scheduler Jobs for Team Knowledge Hub
# Run in an elevated PowerShell prompt from the project root directory.
param(
    [string]$ProjectDir = (Get-Location).Path
)

$ErrorActionPreference = "Stop"
$python = Join-Path $ProjectDir ".venv\Scripts\python.exe"
$manage = Join-Path $ProjectDir "manage.py"
$backupScript = Join-Path $ProjectDir "scripts\backup_pg.ps1"

$tasks = @(
    @{ Name = "TeamHub-SyncAll"; Args = "`"$manage`" sync_all"; Trigger = (New-ScheduledTaskTrigger -Once -At 08:00 -RepetitionInterval (New-TimeSpan -Hours 2) -RepetitionDuration (New-TimeSpan -Hours 14)) },
    @{ Name = "TeamHub-PendingFiles"; Args = "`"$manage`" process_pending_files"; Trigger = (New-ScheduledTaskTrigger -Once -At 00:05 -RepetitionInterval (New-TimeSpan -Minutes 10)) },
    @{ Name = "TeamHub-DailyDigest"; Args = "`"$manage`" build_daily_digest"; Trigger = (New-ScheduledTaskTrigger -Daily -At 02:00) },
    @{ Name = "TeamHub-MorningBrief"; Args = "`"$manage`" send_morning_briefing"; Trigger = (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 08:30) }
)

foreach ($t in $tasks) {
    $action = New-ScheduledTaskAction -Execute $python -Argument $t.Args -WorkingDirectory $ProjectDir
    Register-ScheduledTask -TaskName $t.Name -Action $action -Trigger $t.Trigger -Force | Out-Null
    Write-Output "Registered $($t.Name)"
}

$pgAction = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$backupScript`"" -WorkingDirectory $ProjectDir
$pgTrigger = New-ScheduledTaskTrigger -Daily -At 03:00
Register-ScheduledTask -TaskName "TeamHub-PgBackup" -Action $pgAction -Trigger $pgTrigger -Force | Out-Null
Write-Output "Registered TeamHub-PgBackup"
