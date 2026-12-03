@echo off
title AgroSense AI - Servidor FastAPI + Supabase + MQTT
cd /d "%~dp0backend"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] No se encontro el entorno virtual en: %~dp0backend\.venv
    pause
    exit /b 1
)

set LOCAL_IP=
for /f "usebackq delims=" %%i in (`.venv\Scripts\python.exe -c "import socket; s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.connect(('8.8.8.8',80)); print(s.getsockname()[0]); s.close()" 2^>nul`) do set LOCAL_IP=%%i
if "%LOCAL_IP%"=="" for /f "usebackq delims=" %%i in (`.venv\Scripts\python.exe -c "import socket; print(socket.gethostbyname(socket.gethostname()))" 2^>nul`) do set LOCAL_IP=%%i
if "%LOCAL_IP%"=="" set LOCAL_IP=localhost

echo ============================================================================
echo   AGROSENSE AI - SERVIDOR HIDROPONICO MODULAR (FastAPI + MQTT + IA)
echo ============================================================================
echo   Dashboard Web (PC)          : http://localhost:8000
echo   Servidor IA (Celular Wi-Fi) : http://%LOCAL_IP%:8000
echo   Servidor IA (Emulador PC)   : http://10.0.2.2:8000
echo ============================================================================
echo   Para detener el servidor presiona CTRL + C (o cierra esta ventana).
echo.

:: Abre automaticamente el navegador despues de 3 segundos en segundo plano
start "" /b cmd /c "ping -n 4 127.0.0.1 >nul && start http://localhost:8000"

".venv\Scripts\python.exe" -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
pause
