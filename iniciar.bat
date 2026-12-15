@echo off
cd /d "%~dp0"
python -m pip install -q -r requirements.txt
start "Buscador de practicas" /min python app.py
