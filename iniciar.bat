@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo O Python nao foi encontrado. Instale em https://www.python.org/downloads/
  echo e marque a opcao "Add python.exe to PATH" na instalacao.
  pause
  exit /b 1
)
if not exist .venv (
  echo Preparando o programa pela primeira vez. Isso pode demorar alguns minutos...
  python -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install --quiet -r requirements.txt
if errorlevel 1 (
  echo Nao foi possivel instalar as dependencias. Verifique a conexao com a internet.
  pause
  exit /b 1
)
python mexe_boneco.py
