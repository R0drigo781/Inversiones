@echo off
rem Tablero de inversiones (Streamlit). Doble clic para abrirlo en el navegador.
rem Lee los datos de MongoDB Atlas (si no responde, los CSV de data\ de esta carpeta).
rem Para cerrarlo, cierra esta ventana negra.
rem Sirve para revisar el tablero mientras se programa y usa el Python de la computadora.
rem El programa completo, con todas las etapas, es dist\Inversiones\Inversiones.exe.
chcp 65001 >nul
cd /d "%~dp0"
echo Abriendo el tablero en http://localhost:8501 ...
echo Para cerrarlo, cierra esta ventana.
start "" cmd /c "timeout /t 6 >nul & start http://localhost:8501"
python -m streamlit run tablero\app.py
pause
