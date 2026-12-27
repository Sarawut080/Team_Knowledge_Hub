# Nightly PostgreSQL 17 Backup Script (retains 14 days)
param(
    [string]$PgBin = "C:\Program Files\PostgreSQL\17\bin",
    [string]$HostName = "127.0.0.1",
    [int]$Port = 5433,
    [string]$UserName = "postgres",
    [string]$DbName = "team_hub",
    [string]$BackupDir = "D:\team-hub-files\backups",
    [int]$RetentionDays = 14
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null

$stamp = Get-Date -Format "yyyy-MM-dd"
$outFile = Join-Path $BackupDir "pg_${DbName}_${stamp}.dump"

# Set PGPASSWORD in Windows Credential Manager or Scheduled Task environment before running
& (Join-Path $PgBin "pg_dump.exe") -h $HostName -p $Port -U $UserName -Fc -f $outFile $DbName

Get-ChildItem -Path $BackupDir -Filter "pg_${DbName}_*.dump" |
    Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$RetentionDays) } |
    Remove-Item -Force

Write-Output "Backup complete: $outFile"
