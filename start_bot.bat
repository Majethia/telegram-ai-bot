@echo off
echo ===============================================
echo    Starting Telegram AI Bot
echo ===============================================
echo.

REM Check if virtual environment exists
if not exist "venv\" (
    echo Creating virtual environment...
    python -m venv venv
    echo.
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Check if .env exists
if not exist ".env" (
    echo.
    echo ERROR: .env file not found!
    echo Please run setup.py first or copy env_example.txt to .env
    echo.
    pause
    exit /b 1
)

REM Start the bot
echo.
echo Starting bot...
echo Press Ctrl+C to stop the bot
echo.
python main.py

pause

