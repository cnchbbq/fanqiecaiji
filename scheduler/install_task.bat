@echo off
rem Register a daily Windows Task Scheduler job at 15:30 that runs the crawl + dashboard refresh.
rem Run this file as the target user (double-click). Requires no admin for a per-user task.
set ROOT=E:\projeck\my_project\0812_fanqienovel_caiji
set BAT=%ROOT%\scheduler\run_daily.bat
schtasks /create /tn "FanqieRankDaily" /tr "%BAT%" /sc daily /st 15:30 /f
echo Task created. Verify with: schtasks /query /tn "FanqieRankDaily"
pause
