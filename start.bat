@echo off
REM Find the directory where the script is located
set "script_dir=%~dp0"

REM Activate virtual environment if it exists
if exist "%script_dir%venv\Scripts\activate.bat" (
    echo "Activating virtual environment..."
    call "%script_dir%venv\Scripts\activate.bat"
) else (
    echo "Virtual environment not found. Running with system Python."
)

REM Run the main Python application
echo "Starting application..."
python "%script_dir%src\main.py"

pause
