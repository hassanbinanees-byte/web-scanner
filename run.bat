@echo off
echo ==========================================
echo    WebScaner - Starting the app...
echo ==========================================
echo.
echo Installing dependencies (first time only)...
pip install -r requirements.txt >nul 2>&1
echo.
echo Starting WebScaner on http://localhost:5000
echo Open your browser and go to: http://localhost:5000
echo.
echo Press Ctrl+C to stop the server.
echo ==========================================
echo.
python app.py
pause
