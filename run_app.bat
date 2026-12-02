@echo off
title HarborWing Air - CRUD Web Application
cd /d "%~dp0"
echo ========================================================
echo Starting HarborWing Air Management Portal...
echo URL: http://localhost:5000
echo ========================================================
start "" http://localhost:5000
python app.py
pause
