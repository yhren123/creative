@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" goto venv
where pythonw >nul 2>nul
if not errorlevel 1 goto sys
where pyw >nul 2>nul
if not errorlevel 1 goto launcher
goto nopython

:venv
start "" ".venv\Scripts\pythonw.exe" "桌宠.py"
goto end

:sys
start "" pythonw "桌宠.py"
goto end

:launcher
start "" pyw -3 "桌宠.py"
goto end

:nopython
echo.
echo 没找到 pythonw.exe。
echo 请先安装 Python 3.11 以上版本，安装时勾选 "Add python.exe to PATH"。
echo.
pause

:end
