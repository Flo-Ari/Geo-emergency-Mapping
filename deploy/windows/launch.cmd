@echo off
setlocal
chcp 65001 >nul
set "APP_ROOT=%~dp0..\.."
set "ACTION=%~1"
if "%ACTION%"=="" set "ACTION=start"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 "%APP_ROOT%\deploy\manage.py" %ACTION%
) else (
  python "%APP_ROOT%\deploy\manage.py" %ACTION%
)
if errorlevel 1 (
  echo Requires Python 3.10+ and Docker Desktop with Linux containers.
  echo Private seed downloads require gh auth login or GITHUB_TOKEN / SEED_URL.
  pause
  exit /b 1
)
