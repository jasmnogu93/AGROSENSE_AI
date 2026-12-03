@echo off
title AgroSense AI - Preparador y Lanzador de Presentacion
cd /d "%~dp0"

if not exist "backend\.venv\Scripts\python.exe" (
    echo [ERROR] No se encontro el entorno virtual en: %~dp0backend\.venv
    pause
    exit /b 1
)

:MENU
set LOCAL_IP=
for /f "usebackq delims=" %%i in (`backend\.venv\Scripts\python.exe scripts\check_demo.py --ip-only 2^>nul`) do set LOCAL_IP=%%i
if "%LOCAL_IP%"=="" set LOCAL_IP=localhost

cls
echo ============================================================================
echo   AGROSENSE AI - MENU DE PRESENTACION Y PUESTA EN MARCHA
echo ============================================================================
echo   Dashboard Web (PC)          : http://localhost:8000
echo   Servidor IA (Celular Wi-Fi) : http://%LOCAL_IP%:8000
echo   Servidor IA (Emulador PC)   : http://10.0.2.2:8000
echo ============================================================================
echo.
echo   [1] Diagnostico completo + Encender Servidor (RECOMENDADO)
echo   [2] Abrir puerto 8000 en Firewall de Windows (solo 1 vez, pide Admin)
echo   [3] Instalar APK actualizada (ASAIapp) en celular por cable USB
echo   [4] Salir
echo.
set "OP="
set /p "OP=Elige una opcion [1-4]: "

if "%OP%"=="1" goto START_SERVER
if "%OP%"=="2" goto OPEN_FIREWALL
if "%OP%"=="3" goto INSTALL_APK
if "%OP%"=="4" goto END
goto MENU

:START_SERVER
cls
"backend\.venv\Scripts\python.exe" "scripts\check_demo.py"
echo.
if not "%LOCAL_IP%"=="localhost" (
    <nul set /p="http://%LOCAL_IP%:8000" | clip
    echo [TIP] URL copiada al portapapeles: http://%LOCAL_IP%:8000
    echo       En el celular abre ASAIapp, pegala abajo y toca Guardar.
) else (
    echo [AVISO] No se detecto IP de red Wi-Fi/Hotspot. Verifica tu conexion.
)
echo.
echo   Para detener el servidor presiona CTRL + C (o cierra esta ventana).
echo ============================================================================
start "" /b cmd /c "ping -n 4 127.0.0.1 >nul && start http://localhost:8000"
cd /d "%~dp0backend"
".venv\Scripts\python.exe" -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
cd /d "%~dp0"
pause
goto MENU

:OPEN_FIREWALL
echo.
echo Abriendo puerto TCP 8000 (Publico y Privado) en Firewall de Windows...
powershell -NoProfile -Command "Start-Process cmd -Verb RunAs -Wait -ArgumentList '/c netsh advfirewall firewall delete rule name=\"AgroSense AI Port 8000\" >nul 2>&1 & netsh advfirewall firewall add rule name=\"AgroSense AI Port 8000\" dir=in action=allow protocol=TCP localport=8000 profile=any'"
echo [OK] Regla 'AgroSense AI Port 8000' configurada (si aceptaste el permiso de Administrador).
pause
goto MENU

:INSTALL_APK
echo.
set "ADB=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"
set "APK=%~dp0ASAIapp\app\build\outputs\apk\debug\app-debug.apk"
if not exist "%ADB%" (
    echo [ERROR] No se encontro adb.exe en: %ADB%
    pause
    goto MENU
)
if not exist "%APK%" (
    echo [ERROR] No se encontro el APK en: %APK%
    pause
    goto MENU
)
echo Dispositivos conectados por USB:
"%ADB%" devices
echo.
echo Instalando ASAIapp en el dispositivo conectado (con permisos de red local)...
"%ADB%" install -r -g "%APK%"
if errorlevel 1 (
    echo [ERROR] No se pudo instalar. Verifica cable USB, Depuracion USB o que solo haya 1 dispositivo conectado.
) else (
    echo [OK] ASAIapp instalada correctamente en el dispositivo.
)
pause
goto MENU

:END
exit /b 0
