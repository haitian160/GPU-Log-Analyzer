@echo off
echo ========================================
echo   GPU Log Analyzer - Build Script
echo ========================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found!
    echo Please install Python 3.8+ from https://www.python.org/
    pause
    exit /b 1
)

echo [1/4] Installing dependencies...
pip install flask pyinstaller --quiet

echo [2/4] Cleaning old builds...
if exist "dist" rmdir /s /q dist
if exist "build" rmdir /s /q build

echo [3/4] Building executable...
pyinstaller --onefile --name GPU_Log_Analyzer --add-data "templates;templates" --add-data "modules;modules" --hidden-import flask --hidden-import werkzeug --hidden-import zipfile app.py

echo [4/4] Complete!
echo.
echo ========================================
echo   Build successful!
echo   Executable: dist\GPU_Log_Analyzer.exe
echo ========================================
echo.
echo To run: dist\GPU_Log_Analyzer.exe
echo.
pause
