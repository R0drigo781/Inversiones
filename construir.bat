@echo off
rem ======================================================================
rem CONSTRUIR Inversiones.exe (fase 6 del ejecutable, 25/11/2026)
rem Doble clic aqui. Usa el Python del proyecto (.venv) y la receta
rem inversiones.spec. Resultado: dist\Inversiones\Inversiones.exe
rem Tarda unos 4 minutos. Necesita el .env con BANXICO_TOKEN y MONGODB_URI
rem (los tokens quedan dentro del .exe; el .env no se copia).
rem Para pruebas automaticas: CONSTRUIR_SIN_PAUSA=1 no espera una tecla.
rem ======================================================================
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Falta el entorno .venv. Crealo con: python -m venv .venv
    echo y luego instala los paquetes: .venv\Scripts\python -m pip install -r requirements.txt
    goto :error
)
if not exist ".env" (
    echo Falta el archivo .env con BANXICO_TOKEN y MONGODB_URI.
    goto :error
)
echo Construyendo Inversiones.exe, tarda unos 4 minutos...
".venv\Scripts\python.exe" -m PyInstaller inversiones.spec --noconfirm --clean
if errorlevel 1 goto :error
rem La carpeta build\ guarda una copia intermedia con los tokens: se borra.
if exist build rmdir /s /q build
if exist secretos.py del /q secretos.py
echo.
echo Listo: dist\Inversiones\Inversiones.exe
echo Para entregarlo se comprime la carpeta dist\Inversiones completa.
if not defined CONSTRUIR_SIN_PAUSA pause
exit /b 0

:error
echo.
echo No se pudo construir el .exe. Revisa los mensajes de arriba.
if exist secretos.py del /q secretos.py
if not defined CONSTRUIR_SIN_PAUSA pause
exit /b 1
