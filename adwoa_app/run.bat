@echo off
REM Starts Adwoa. Run install.bat once first on a new machine.
call "%~dp0.venv\Scripts\activate.bat"
py "%~dp0server.py"
pause
