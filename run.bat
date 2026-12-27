@echo off
title Sentence Lab
cd /d "%~dp0"
python --version >nul 2>&1
if errorlevel 1 (
  echo Sentence Lab needs Python. Install it from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH". Then start this file again.
  pause
  exit /b 1
)
python run.py
if errorlevel 1 pause
