$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = (Get-Command python).Source
$actionDaily = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$root\scripts\run_daily.ps1`"" -WorkingDirectory $root
$triggerDaily = New-ScheduledTaskTrigger -Daily -At 08:30
Register-ScheduledTask -TaskName "ContestScout-Daily" -Action $actionDaily -Trigger $triggerDaily -Description "赛事雷达每日匹配/日报/工作台" -Force | Out-Null
Write-Host "已注册 ContestScout-Daily（每天 08:30）"
