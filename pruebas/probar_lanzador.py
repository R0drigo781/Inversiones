"""
PROBAR EL LANZADOR O EL .EXE DE PRINCIPIO A FIN
===============================================
Arranca el lanzador (o Inversiones.exe), espera a que el tablero responda, recorre
las 7 páginas con ver_paginas.py y al final cierra todo.

Uso, desde la carpeta del proyecto:
  python pruebas/probar_lanzador.py .venv\\Scripts\\python.exe lanzador.py
  python pruebas/probar_lanzador.py <carpeta del .exe> <carpeta del .exe>\\Inversiones.exe
  (si el primer argumento es una carpeta, el programa corre desde ahí)

Variables de entorno opcionales:
  SIN_PYTHON=1  simula una PC sin Python: el PATH solo tiene Windows y se quitan
                PYTHONHOME, PYTHONPATH, VIRTUAL_ENV y CONDA_PREFIX.
  SIN_ATLAS=1   pone MONGODB_URI vacío.
  SIN_TOKENS=1  no lee el .env ni pasa tokens: sirve para comprobar que Inversiones.exe usa
                los que lleva adentro (secretos.py, fase 6). Además quita BANXICO_TOKEN,
                MONGODB_URI y MONGODB_BD del ambiente, por si estuvieran definidas.
  SIN_INTERNET=1  simula que no hay internet para las descargas: manda las
                peticiones HTTP a un proxy que no existe (127.0.0.1:9). MongoDB
                Atlas no usa proxy, así que la base sí responde.
  ATLAS_FALSO=1 pone una MONGODB_URI que no responde (127.0.0.1:9): así se prueba qué
                ve la persona cuando Atlas no contesta (fase 5). Junto con
                INVERSIONES_SOLO_ATLAS=1 y VER_PAGINAS_ESPERAR="Conectando con la base de
                datos", revisa en Edge que las 7 páginas muestren la espera.
  ESPERA_LANZADOR=<s>  segundos máximos de espera al tablero (normal: 1800,
                porque desde la fase 4 antes del tablero corren las etapas).
Las variables INVERSIONES_* (por ejemplo INVERSIONES_PRUEBA_FALLA) pasan tal cual
al lanzador; ver su docstring.

Si el lanzador termina sin abrir el tablero (por ejemplo, la primera vez sin
internet), la prueba muestra su código de salida y sus últimas líneas.

Secretos: lee las llaves del .env del proyecto y se las pasa al programa por variables
de entorno, SIN imprimirlas (con el lanzador en VS Code no hace falta, porque cada etapa
lee el .env; desde la fase 6 el .exe lleva sus tokens adentro: probarlo con SIN_TOKENS=1).
Siempre pone INVERSIONES_SIN_NAVEGADOR=1 para no abrir el navegador.

La salida del programa se guarda en la carpeta temporal de Windows
(inversiones_pruebas\\lanzador_prueba.log) y se muestran sus últimas líneas.
"""
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

PROYECTO = Path(__file__).resolve().parents[1]
CARPETA_TEMPORAL = Path(tempfile.gettempdir()) / "inversiones_pruebas"
BITACORA = CARPETA_TEMPORAL / "lanzador_prueba.log"
ESPERA_MAXIMA_S = int(os.getenv("ESPERA_LANZADOR", "1800"))


def ambiente():
    """Variables de entorno para el programa que se prueba."""
    env = dict(os.environ, INVERSIONES_SIN_NAVEGADOR="1", PYTHONIOENCODING="utf-8")
    if os.getenv("SIN_TOKENS"):
        for llave in ("BANXICO_TOKEN", "MONGODB_URI", "MONGODB_BD"):
            env.pop(llave, None)
    elif os.getenv("SIN_ATLAS"):
        env["MONGODB_URI"] = ""
    elif os.getenv("ATLAS_FALSO"):
        env["MONGODB_URI"] = "mongodb://127.0.0.1:9/"   # nadie escucha ahí: Atlas "no responde"
    elif (PROYECTO / ".env").exists():
        for linea in (PROYECTO / ".env").read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.strip().startswith("#"):
                llave, valor = linea.split("=", 1)
                env.setdefault(llave.strip(), valor.strip().strip('"').strip("'"))
    if os.getenv("SIN_PYTHON"):
        env["PATH"] = r"C:\Windows\System32;C:\Windows"
        for llave in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "CONDA_PREFIX"):
            env.pop(llave, None)
    if os.getenv("SIN_INTERNET"):
        for llave in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
            env[llave] = "http://127.0.0.1:9"
        env["NO_PROXY"] = env["no_proxy"] = "localhost,127.0.0.1"  # el tablero sí responde
    return env


def main():
    """Arranca el programa, espera "Tablero listo", revisa las 7 páginas y cierra todo.

    Regresa 0 si todo salió bien, 1 si algo falló y 2 si faltan los argumentos.
    """
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    if Path(sys.argv[1]).is_dir():
        carpeta, comando = sys.argv[1], sys.argv[2:]
    else:
        carpeta, comando = str(PROYECTO), sys.argv[1:]
    # Windows no encuentra un programa con ruta relativa (".venv/Scripts/python.exe"):
    # se convierte en ruta completa, tomando como base la carpeta donde va a correr.
    programa = Path(comando[0])
    if not programa.is_absolute() and (Path(carpeta) / programa).exists():
        comando[0] = str((Path(carpeta) / programa).resolve())
    CARPETA_TEMPORAL.mkdir(parents=True, exist_ok=True)
    with open(BITACORA, "w", encoding="utf-8") as salida:
        proceso = subprocess.Popen(comando, cwd=carpeta, env=ambiente(), stdout=salida,
                                   stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    inicio = time.time()
    url = None
    resultado = 1
    try:
        while time.time() - inicio < ESPERA_MAXIMA_S:
            texto = BITACORA.read_text(encoding="utf-8", errors="replace")
            encontrado = re.search(r"Tablero listo en (http://localhost:\d+)", texto)
            if encontrado:
                url = encontrado.group(1)
                break
            if proceso.poll() is not None:  # el programa terminó antes de tiempo
                break
            time.sleep(1)
        print(f"Arranque: {time.time() - inicio:.0f} s; url={url}; "
              f"sigue corriendo={proceso.poll() is None}")
        if url is None and proceso.poll() is not None:
            print(f"El lanzador terminó sin abrir el tablero, con código {proceso.returncode}.")
        if url:
            salud = urllib.request.urlopen(url + "/_stcore/health", timeout=5).read().decode()
            print("health:", salud)
            resultado = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("ver_paginas.py")), url],
                env=dict(os.environ, PYTHONIOENCODING="utf-8"), timeout=900).returncode
    finally:
        # /T cierra también los procesos hijos (las etapas, Streamlit)
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proceso.pid)], capture_output=True)
    texto = BITACORA.read_text(encoding="utf-8", errors="replace")
    print("---- salida del programa (últimas líneas) ----")
    print("\n".join(texto.splitlines()[-25:]))
    return resultado


if __name__ == "__main__":
    sys.exit(main())
