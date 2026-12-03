@echo off
REM Adwoa - one-time setup on a new machine.
REM Run this once after copying the whole adwoa_app folder here. Needs internet access
REM (to download packages, and the ~3 GB base model the first time server.py runs).

echo === Adwoa setup ===
echo.

where py >nul 2>nul
if errorlevel 1 (
    echo Python was not found ^(the 'py' command^). Install Python 3.10+ from python.org first,
    echo making sure "Add python.exe to PATH" is checked during install, then run this again.
    pause
    exit /b 1
)

if not exist "%~dp0model\adwoa_lora" (
    echo WARNING: model\adwoa_lora is missing from this folder.
    echo Adwoa's trained adapter needs to be copied in here too - this folder alone is just
    echo the code. Copy the whole adwoa_app folder, including model\adwoa_lora, from the
    echo machine it was trained on.
    echo.
)

echo Creating a virtual environment in .venv ...
py -m venv "%~dp0.venv"

echo Activating it...
call "%~dp0.venv\Scripts\activate.bat"

echo.
REM Installers (like this one, run from Inno Setup) are often 32-bit processes.
REM On 64-bit Windows, a 32-bit process asking for C:\Windows\System32\nvidia-smi.exe
REM gets silently redirected to SysWOW64 instead, where it doesn't exist - so a plain
REM "where nvidia-smi" can wrongly say "no GPU" on a machine that has one. Sysnative
REM is the special path that bypasses that redirection, so we check that too, plus
REM the usual separate NVIDIA install folder, before concluding there's no GPU.
set "NVSMI_FOUND="
where nvidia-smi >nul 2>nul && set "NVSMI_FOUND=1"
if not defined NVSMI_FOUND if exist "%SystemRoot%\Sysnative\nvidia-smi.exe" set "NVSMI_FOUND=1"
if not defined NVSMI_FOUND if exist "%SystemRoot%\System32\nvidia-smi.exe" set "NVSMI_FOUND=1"
if not defined NVSMI_FOUND if exist "%ProgramFiles%\NVIDIA Corporation\NVSMI\nvidia-smi.exe" set "NVSMI_FOUND=1"

if not defined NVSMI_FOUND (
    echo No NVIDIA GPU detected on this machine - installing the CPU-only build of torch.
    echo Adwoa will still work, just slower per answer than on a machine with a GPU.
    echo ^(If you're sure this machine DOES have an NVIDIA GPU, open a normal Command Prompt
    echo and run "nvidia-smi" to double check, then see docs\FINETUNE.md for re-running
    echo setup with the CUDA build by hand.^)
    py -m pip install torch
) else (
    echo NVIDIA GPU detected - installing the CUDA build of torch.
    echo If this machine's GPU is older than an RTX 50-series, cu128 may not be right for it;
    echo see docs\FINETUNE.md in the main project for how to pick the correct one.
    py -m pip install torch --index-url https://download.pytorch.org/whl/cu128
)

echo.
echo Installing the rest of Adwoa's requirements...
py -m pip install -r "%~dp0requirements.txt"

echo.
echo === Setup done. Run run.bat to start Adwoa. ===
pause
