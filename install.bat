@echo off
REM Installation script for PyRehearse
REM Works on Windows

echo ==================================================
echo   Installing PyRehearse
echo ==================================================
echo.

REM Check if pip is available
where pip >nul 2>nul
if %errorlevel% neq 0 (
    where pip3 >nul 2>nul
    if %errorlevel% neq 0 (
        echo ERROR: pip is not installed.
        echo Please install Python from https://www.python.org/downloads/
        echo Make sure to check "Add Python to PATH" during installation.
        pause
        exit /b 1
    ) else (
        set PIP_CMD=pip3
    )
) else (
    set PIP_CMD=pip
)

echo Installing required packages...
echo.

REM Install the package
%PIP_CMD% install requests beautifulsoup4 packaging click

if %errorlevel% neq 0 (
    echo.
    echo Failed to install dependencies.
    pause
    exit /b 1
)

echo.
echo Installing pyrehearse from current directory...
echo.

REM Install in editable mode
%PIP_CMD% install -e .

if %errorlevel% equ 0 (
    echo.
    echo ==================================================
    echo   Installation successful!
    echo ==================================================
    echo.
    echo You can now use the 'pyrehearse' command:
    echo   pyrehearse          - Check Python version
    echo   pyrehearse check    - Check Python version
    echo   pyrehearse update   - Update Python
    echo   pyrehearse info     - Show system info
    echo   pyrehearse --help   - Show help
    echo.
    echo Note: You may need to restart your command prompt
    echo       for the changes to take effect.
    echo.
) else (
    echo.
    echo Installation failed.
    echo Please check the error messages above.
    pause
    exit /b 1
)

pause
