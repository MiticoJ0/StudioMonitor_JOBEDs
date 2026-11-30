@echo off
REM aggiorna.bat - scarica l'ultima versione da GitHub e ricrea l'.exe
REM Va messo nella stessa cartella di monitor_gui.py

set REPO=MiticoJ0/StudioMonitor_JOBEDs
set RAMO=main

cd /d "%~dp0"

echo [1/3] Scarico l'ultima versione...
if exist ".git" (
    REM cartella creata con git clone: basta un pull
    git pull
) else (
    REM nessun git: scarico i file singoli (curl e' incluso in Windows 10/11)
    curl -fL -o monitor_gui.py https://raw.githubusercontent.com/%REPO%/%RAMO%/monitor_gui.py
    curl -fL -o crea_exe.bat   https://raw.githubusercontent.com/%REPO%/%RAMO%/crea_exe.bat
)
if errorlevel 1 (
    echo.
    echo Download non riuscito: controlla la connessione o il nome del repository.
    pause
    exit /b 1
)

echo [2/3] Chiudo MonitorFDM se e' aperto...
taskkill /im MonitorFDM.exe /f >nul 2>&1

echo [3/3] Ricreo l'eseguibile...
python -m PyInstaller --noconfirm --onefile --windowed --name MonitorFDM monitor_gui.py
if errorlevel 1 (
    echo.
    echo Errore durante la creazione dell'exe.
    pause
    exit /b 1
)

echo.
echo Fatto: dist\MonitorFDM.exe e' aggiornato.
pause
