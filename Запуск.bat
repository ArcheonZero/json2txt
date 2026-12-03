@echo off
setlocal
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1

rem ------- Find a Python that can run tkinter -------
set "PYWCMD="
for %%V in (-3 -3.13 -3.12 -3.11 -3.10 -3.9 -3.8) do (
  if not defined PYWCMD (
    py %%V -c "import tkinter" >nul 2>nul && set "PYWCMD=pyw %%V"
  )
)
if not defined PYWCMD (
  for %%V in (-3 -3.13 -3.12 -3.11 -3.10 -3.9 -3.8) do (
    if not defined PYWCMD (
      py %%V -c "import tkinter" >nul 2>nul && set "PYWCMD=py %%V"
    )
  )
)
if not defined PYWCMD (
  where pythonw >nul 2>nul && set "PYWCMD=pythonw"
)
if not defined PYWCMD (
  where pyw >nul 2>nul && set "PYWCMD=pyw"
)

if not defined PYWCMD (
  echo.
  echo Python 3.8+ не найден. Установите его с https://www.python.org/downloads/
  echo При установке отметьте галочку "Add python.exe to PATH" и компонент "tcl/tk".
  echo.
  pause
  exit /b 1
)

start "" %PYWCMD% "%~dp0main.py"
endlocal
