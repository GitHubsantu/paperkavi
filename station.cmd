@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if "%1"=="install" goto install
if "%1"=="start" goto station
if "%1"=="health" goto station
if "%1"=="stop" goto station
if "%1"=="check" goto check
echo Usage: station.cmd install [scan] ^| start ^| health ^| stop ^| check
exit /b 2

:install
set "extras="
if "%2"=="scan" set "extras=--extra scan"
uv sync --python 3.12 --locked --no-dev %extras% || exit /b 1
.venv\Scripts\python.exe -m alembic upgrade head || exit /b 1
:check
.venv\Scripts\python.exe -m app.maintenance check
exit /b %errorlevel%

:station
.venv\Scripts\python.exe -m app.station %1
exit /b %errorlevel%
