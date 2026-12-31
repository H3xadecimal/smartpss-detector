@echo off
REM SmartPSS Frame Analyzer - Quick Start
REM Install dependencies and run

echo ========================================
echo SmartPSS Frame Analyzer
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo Error: Python not found. Please install Python 3.10+
    pause
    exit /b 1
)

echo Python found:
python --version
echo.

REM Install dependencies
echo Installing dependencies...
pip install -r requirements.txt -q
pip install ultralytics opencv-python numpy -q
echo Dependencies installed.
echo.

REM Check if config exists
if not exist config.json (
    echo Warning: config.json not found.
    echo Copying config.example.json to config.json
    copy config.example.json config.json
    echo.
    echo Please edit config.json with your settings, then run this script again.
    pause
    exit /b 0
)

REM Run the monitor
echo Starting monitor...
echo Press Ctrl+C to stop
echo.
python monitor.py

pause