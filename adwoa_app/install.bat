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
where nvidia-smi >nul 2>nul
if errorlevel 1 (
    echo No NVIDIA GPU detected on this machine - installing the CPU-only build of torch.
    echo Adwoa will still work, just slower per answer than on a machine with a GPU.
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
