@echo off
REM Crea MonitorFDM.exe a partire da monitor_gui.py
REM Mettere questo file nella stessa cartella di monitor_gui.py e fare doppio clic.

cd /d "%~dp0"
echo Installo le librerie necessarie...
python -m pip install --upgrade pyinstaller numpy matplotlib
if errorlevel 1 (
    echo.
    echo Python non trovato. Installalo da python.org spuntando "Add python.exe to PATH".
    pause
    exit /b 1
)

echo Creo l'eseguibile...
python -m PyInstaller --noconfirm --onefile --windowed --name MonitorFDM monitor_gui.py

echo.
echo Fatto: l'eseguibile e' in dist\MonitorFDM.exe
pause
