@echo off
setlocal
rem Do not let the Python install manager install a runtime automatically.
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
pushd "%~dp0" || goto bad_directory
where py >nul 2>nul
if errorlevel 1 goto try_python
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" >nul 2>nul
if not errorlevel 1 goto run_py

:try_python
where python >nul 2>nul
if errorlevel 1 goto missing_python
python -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" >nul 2>nul
if errorlevel 1 goto missing_python
python web\serve.py %*
goto finished

:run_py
py -3 web\serve.py %*
goto finished

:missing_python
echo AssayGuard requires an installed Python 3.11 or newer.
echo Install Python from https://www.python.org/downloads/windows/ and enable PATH or the Python launcher.
echo Then reopen this folder and try again.
set "result=1"
goto show_error

:finished
set "result=%errorlevel%"
if "%result%"=="0" goto done
echo AssayGuard could not start or stopped with an error. See the message above.
echo If port 8766 is busy, try start-windows.bat --port 8767 from Command Prompt.
goto show_error

:bad_directory
echo Could not open the AssayGuard directory. Extract the entire ZIP before running.
pause
exit /b 1

:show_error
pause

:done
popd
exit /b %result%
