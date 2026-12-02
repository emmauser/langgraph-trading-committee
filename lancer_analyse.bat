@echo off
cd /d "%~dp0"
echo ======================================== >> journal_analyse.txt
echo Lancement du %date% a %time% >> journal_analyse.txt
call .venv\Scripts\activate
set PYTHONIOENCODING=utf-8
python run.py >> journal_analyse.txt 2>&1