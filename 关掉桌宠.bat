@echo off
rem ============================================================
rem  关掉所有桌宠进程（打包版 exe + 源码 python 版），方便重新打包 / 重启
rem
rem  用法：
rem    关掉桌宠.bat            只关闭
rem    关掉桌宠.bat restart    关闭后启动 dist\Ciallo~.exe
rem    关掉桌宠.bat src        关闭后用 启动桌宠.bat 跑源码
rem ============================================================
setlocal
chcp 936 >nul 2>&1
cd /d "%~dp0"
title 关掉桌宠

echo.
echo === 关闭桌宠进程 ===

set "HIT=0"

rem ---------- 1) 打包后的 exe（onefile 会有同名子进程，/T 一起收掉）----------
taskkill /F /T /IM "Ciallo~.exe" >nul 2>&1
if errorlevel 1 goto no_exe
echo   [OK] 已结束 Ciallo~.exe
set "HIT=1"
goto src_step

:no_exe
echo   [--] 没有在跑的 Ciallo~.exe

:src_step
rem ---------- 2) 源码方式启动的 python / pythonw（命令行里带 桌宠.py）----------
rem 只匹配 python 系进程，避免误伤命令行里恰好含 桌宠.py 的其它 shell
powershell -NoProfile -ExecutionPolicy Bypass -Command "$n=0; Get-CimInstance Win32_Process | Where-Object { ($_.Name -eq 'python.exe' -or $_.Name -eq 'pythonw.exe') -and $_.CommandLine -like '*桌宠.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; Write-Output ('   [OK] 已结束源码实例 PID ' + $_.ProcessId); $n++ }; if ($n -eq 0) { Write-Output '   [--] 没有源码方式实例' }"

echo.
echo 完成。文件句柄释放需要一点时间，建议等 1 秒再重新打包。
ping -n 2 127.0.0.1 >nul

if /I "%~1"=="restart" goto do_exe
if /I "%~1"=="src" goto do_src
goto end

rem ---------- 可选：关完直接重启 ----------
:do_exe
if exist "%~dp0dist\Ciallo~.exe" goto start_dist
if exist "%~dp0Ciallo~.exe" goto start_top
echo   [!!] 没找到 Ciallo~.exe，跳过启动
goto end

:start_dist
echo   启动 dist\Ciallo~.exe ...
start "" "%~dp0dist\Ciallo~.exe"
goto end

:start_top
echo   启动 Ciallo~.exe ...
start "" "%~dp0Ciallo~.exe"
goto end

:do_src
if not exist "%~dp0启动桌宠.bat" goto no_src
echo   用 启动桌宠.bat 启动源码 ...
call "%~dp0启动桌宠.bat"
goto end

:no_src
echo   [!!] 没找到 启动桌宠.bat
goto end

:end
endlocal
