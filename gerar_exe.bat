@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo O Python nao foi encontrado. Instale em https://www.python.org/downloads/
  pause
  exit /b 1
)
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --quiet -r requirements.txt pyinstaller
pyinstaller --noconfirm --windowed --name MexeBoneco --collect-all imageio_ffmpeg mexe_boneco.py
echo.
echo Pronto. O programa esta na pasta dist\MexeBoneco (abra MexeBoneco.exe).
pause
