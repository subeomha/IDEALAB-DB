@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info[:2] < (3, 10))" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info[:2] < (3, 10))" >nul 2>&1 && set "PY=python"
if not defined PY goto nopython
%PY% -X utf8 setup.py %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
:nopython
echo Python 3.10 이상 설치 필요: https://www.python.org/downloads/
echo 설치할 때 "Add python.exe to PATH" 선택
if "%~1"=="" pause
exit /b 1
