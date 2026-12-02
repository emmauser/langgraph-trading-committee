@echo off
echo Lancement de l'évaluation du Backtest (17h30)...
cd /d "D:\CentralSupelec\Projet industriel\projet-finance"
call .venv\Scripts\activate
set PYTHONIOENCODING=utf-8
python evaluator.py