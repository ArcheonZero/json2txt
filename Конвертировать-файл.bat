@echo off
setlocal
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1

if "%~1"=="" (
  echo.
  echo Перетащите JSON-файл прямо на этот файл - и конвертер сохранит TXT рядом с ним.
  echo.
  pause
  exit /b 1
)

set "PYCMD="
for %%V in (-3 -3.13 -3.12 -3.11 -3.10 -3.9 -3.8) do (
  if not defined PYCMD (
    py %%V -c "import json" >nul 2>nul && set "PYCMD=py %%V"
  )
)
if not defined PYCMD (
  where python >nul 2>nul && set "PYCMD=python"
)
if not defined PYCMD (
  echo.
  echo Python 3.8+ не найден. Установите его с https://www.python.org/downloads/
  echo.
  pause
  exit /b 1
)

:loop
if "%~1"=="" goto done
echo.
echo === Файл: %~nx1 ===
%PYCMD% "%~dp0converter_core.py" "%~1"
shift
goto loop

:done
echo.
pause
endlocal
