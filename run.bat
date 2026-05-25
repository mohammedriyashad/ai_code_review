@echo off
echo ===================================================
echo   AI-Powered Code Review Assistant - Launcher
echo ===================================================
echo.

:: Check for python installation
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH!
    echo Please install Python 3.9+ and try again.
    pause
    exit /b 1
)

:: Create virtual environment if it doesn't exist
if not exist .venv (
    echo [INFO] Creating Python virtual environment (.venv)...
    python -m venv .venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create virtual environment!
        pause
        exit /b 1
    )
)

:: Activate virtual environment
echo [INFO] Activating virtual environment...
call .venv\Scripts\activate.bat

:: Install dependencies
echo [INFO] Installing/Updating dependencies from requirements.txt...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [ERROR] Failed to install dependencies!
    pause
    exit /b 1
)

:: Create .env if it doesn't exist
if not exist .env (
    echo [INFO] Creating default .env configuration file...
    echo GEMINI_API_KEY= > .env
    echo GITHUB_PAT= >> .env
    echo DEFAULT_MODEL=gemini-1.5-flash >> .env
)

echo.
echo ===================================================
echo   Startup Successful!
echo   Application running at: http://localhost:8000
echo   Press Ctrl+C in this terminal to stop the server.
echo ===================================================
echo.

uvicorn main:app --reload --host 127.0.0.1 --port 8000

pause
