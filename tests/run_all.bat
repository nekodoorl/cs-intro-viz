@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."

echo ============================================
echo   Base Converter - self test
echo ============================================
echo.

echo [1/2] unittest + acceptance tests
python -m unittest discover -s tests -t .
if errorlevel 1 goto fail

echo.
echo [2/2] demo: 156 (base 10) -^> base 2
python -m core.steps 156 10 2
if errorlevel 1 goto fail

echo.
echo ============================================
echo   ALL CHECKS PASSED
echo ============================================
pause
exit /b 0

:fail
echo.
echo ============================================
echo   SOME CHECKS FAILED - see output above
echo ============================================
pause
exit /b 1
