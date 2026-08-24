@echo off
set ROOT=E:\projeck\my_project\0812_fanqienovel_caiji
set PY=C:\Users\EDY\.workbuddy\binaries\python\envs\fanqie\Scripts\python.exe
set LOG=%ROOT%\logs\daily.log
if not exist "%ROOT%\logs" mkdir "%ROOT%\logs"
cd /d "%ROOT%"
echo [%date% %time%] === FanqieRank daily start === >> "%LOG%"
"%PY%" src\pipeline.py >> "%LOG%" 2>&1
echo [%date% %time%] pipeline exit=%errorlevel% >> "%LOG%"
"%PY%" src\report.py >> "%LOG%" 2>&1
echo [%date% %time%] report exit=%errorlevel% >> "%LOG%"
echo [%date% %time%] === done === >> "%LOG%"
