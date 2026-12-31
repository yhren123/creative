@echo off
rem ============================================================
rem  把当前构建同步到 dist-share，并共享给局域网（只读）
rem  需要管理员权限：双击后会弹出 UAC，点是即可
rem
rem  共享名固定为 pet，同事访问：\\本机名\pet\Ciallo~.exe
rem  取消共享：net share pet /delete  （管理员 cmd）
rem ============================================================
chcp 936 >nul 2>&1
net session >nul 2>&1
if errorlevel 1 goto elevate

cd /d "%~dp0"
set "SRC=%~dp0dist"
set "DST=%~dp0dist-share"
set "SHARE=pet"

if exist "%SRC%\Ciallo~.exe" goto sync
echo [!!] 没找到 dist\Ciallo~.exe，先打包再运行本脚本
pause
exit /b 1

:sync
if exist "%DST%" goto copy
mkdir "%DST%"

:copy
echo 正在同步最新构建到 dist-share ...
copy /Y "%SRC%\Ciallo~.exe" "%DST%\" >nul
if exist "%SRC%\大肥鱼桌宠_便携包.zip" copy /Y "%SRC%\大肥鱼桌宠_便携包.zip" "%DST%\" >nul
if exist "%SRC%\台词.json" copy /Y "%SRC%\台词.json" "%DST%\" >nul
rem 你自己的配置和收到的文件绝不能共享出去
if exist "%DST%\config.json" del /f /q "%DST%\config.json" >nul 2>&1
if exist "%DST%\tasks.json" del /f /q "%DST%\tasks.json" >nul 2>&1
if exist "%DST%\received" rd /s /q "%DST%\received" >nul 2>&1

net share %SHARE% /delete >nul 2>&1
net share %SHARE%="%DST%" /GRANT:Everyone,READ >nul
if errorlevel 1 goto fail

echo.
echo [OK] 已共享（只读）
echo      本机目录: %DST%
echo      同事访问: \\%COMPUTERNAME%\%SHARE%\
echo      程序路径: \\%COMPUTERNAME%\%SHARE%\Ciallo~.exe
echo.
echo 提醒他：先复制到自己电脑，再双击运行，不要在共享上直接跑。
echo.
pause
exit /b 0

:fail
echo [!!] 创建共享失败：共享名可能被占用，或权限不足
pause
exit /b 1

:elevate
powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
exit /b
