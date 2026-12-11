# -*- mode: python ; coding: utf-8 -*-
"""
RECETA PARA CONSTRUIR Inversiones.exe CON PYINSTALLER (fase 6 del ejecutable, 25/11/2026)
=======================================================================================
No se corre directo: la usa construir.bat (doble clic) con el Python del proyecto:
    .venv\\Scripts\\python -m PyInstaller inversiones.spec --noconfirm --clean

Resultado: dist/Inversiones/ con Inversiones.exe y la carpeta _internal/ (modo carpeta,
"onedir"). No se usa --onefile: tendría que descomprimir ~400 MB cada vez que se abre.

Qué mete al .exe:
  1. lanzador.py (el programa principal) y todo lo que importa, también la ventana de
     carga (ventana_carga/, con tkinter; 27/11/2026). El .exe ya no abre ventana negra
     (console=False).
  2. El código del proyecto como archivos: tablero/, extraccion/, Transformacion/ y
     basedatos/. El lanzador los corre desde _internal/ ("Inversiones.exe --etapa x").
  3. Los módulos que usa ese código. PyInstaller no los ve solos, porque el código va
     como archivos y no lo analiza; por eso se buscan aquí con `ast` (todos los "import"
     del código del proyecto que no son del propio proyecto, TANTO de Python como de
     terceros) y se agregan como hiddenimports, más los que se cargan por dentro (EXTRAS).
     Ojo (25/11/2026): al principio solo se agregaban los de terceros y el .exe falló con
     "No module named 'urllib.robotparser'": ese módulo de Python solo lo usa la extracción
     (robots.txt), y PyInstaller solo mete los de Python que usa el código que analiza.
  4. secretos.py con los tokens del .env (BANXICO_TOKEN y MONGODB_URI), dentro del archivo
     comprimido del .exe y no como archivo visible (decisión del 24/11/2026). Se
     genera al empezar, sin imprimir los valores, y se borra al terminar (también si la
     construcción falla). Está en .gitignore y nunca va en el código del zip.

Tarda unos 4 minutos. Los avisos "Hidden import ... not found" de algunas librerías
opcionales (charset_normalizer, pycparser, scipy.special._cdflib...) son normales.
"""
import ast
import importlib.util
import sys
from pathlib import Path

from dotenv import dotenv_values
from PyInstaller.utils.hooks import collect_all, collect_submodules

PROYECTO = Path(SPECPATH)                       # SPECPATH la pone PyInstaller: carpeta de este archivo
CARPETAS_CODIGO = ["tablero", "extraccion", "Transformacion", "basedatos"]
SECRETOS = PROYECTO / "secretos.py"
LLAVES_OBLIGATORIAS = ["BANXICO_TOKEN", "MONGODB_URI"]
LLAVES_OPCIONALES = ["MONGODB_BD"]
# Librerías completas (código, archivos de datos y DLL):
#   streamlit (su página web), plotly (plotly.js y plantillas), yfinance y curl_cffi
#   (la conexión con Yahoo; trae su propia DLL de libcurl).
PAQUETES_COMPLETOS = ["streamlit", "plotly", "yfinance", "curl_cffi"]
# Librerías con módulos que se cargan por dentro según haga falta.
PAQUETES_CON_SUBMODULOS = ["pymongo", "dns"]    # dns: para las direcciones mongodb+srv:// de Atlas
EXTRAS = [
    "scipy.stats",                          # pandas la usa por dentro para Spearman (análisis)
    # SciPy 1.16 trae un módulo interno nuevo que sus partes en C cargan por dentro; esta
    # versión de PyInstaller no lo conoce (el .exe falló con "No module named
    # 'scipy._cyutility'" el 25/11/2026).
    "scipy._cyutility",
    "lxml", "lxml.etree", "bs4.builder._lxml",  # BeautifulSoup(html, "lxml") en la extracción
    "matplotlib.backends.backend_agg",      # gráficas sin ventana: matplotlib.use("Agg")
    "secretos",                             # los tokens (ver arriba)
]


def generar_secretos():
    """Escribe secretos.py con los tokens del .env. Solo imprime los NOMBRES de las llaves."""
    valores = dotenv_values(PROYECTO / ".env")
    faltan = [llave for llave in LLAVES_OBLIGATORIAS if not valores.get(llave)]
    if faltan:
        raise SystemExit(f"Faltan en el .env: {', '.join(faltan)}. No se construyó el .exe.")
    variables = {llave: valores[llave] for llave in LLAVES_OBLIGATORIAS + LLAVES_OPCIONALES
                 if valores.get(llave)}
    SECRETOS.write_text(
        '"""Generado por inversiones.spec al construir el .exe. NO se publica."""\n'
        f"VARIABLES = {variables!r}\n", encoding="utf-8")
    print(f"secretos.py generado con las llaves: {', '.join(variables)}")


def archivos_de_codigo():
    """(archivo, carpeta destino) de cada archivo de las CARPETAS_CODIGO, sin __pycache__."""
    datos = []
    for carpeta in CARPETAS_CODIGO:
        for ruta in sorted((PROYECTO / carpeta).rglob("*")):
            if ruta.is_file() and "__pycache__" not in ruta.parts and ruta.suffix != ".pyc":
                datos.append((str(ruta), ruta.parent.relative_to(PROYECTO).as_posix()))
    return datos


def modulos_del_codigo():
    """Módulos que importa el código del proyecto (con `ast`, sin correrlo), de Python y de terceros.

    Solo se quitan los del propio proyecto (nombres de sus archivos y carpetas). Así, si una
    etapa importa un módulo nuevo, entra solo.
    """
    rutas = [r for c in CARPETAS_CODIGO for r in (PROYECTO / c).rglob("*.py")
             if "__pycache__" not in r.parts]
    propios = {r.stem for r in rutas} | {parte for r in rutas for parte in r.relative_to(PROYECTO).parts}
    modulos = set()
    for ruta in rutas:
        for nodo in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
            if isinstance(nodo, ast.Import):
                modulos.update(alias.name for alias in nodo.names)
            elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module:
                modulos.add(nodo.module)
    return sorted(m for m in modulos if m.split(".")[0] not in propios)


def dll_de_curl_cffi():
    """La DLL de libcurl que curl_cffi trae en site-packages/curl_cffi.libs/.

    curl_cffi la busca justo en esa carpeta al arrancar (os.add_dll_directory), así que se
    copia a _internal/curl_cffi.libs/ con el mismo nombre.
    """
    carpeta = Path(importlib.util.find_spec("curl_cffi").origin).parent.parent / "curl_cffi.libs"
    return [(str(dll), "curl_cffi.libs") for dll in sorted(carpeta.glob("*.dll"))]


generar_secretos()
try:
    datas = archivos_de_codigo()
    binaries = dll_de_curl_cffi()
    modulos = modulos_del_codigo()
    hiddenimports = modulos + EXTRAS
    for paquete in PAQUETES_COMPLETOS:
        d, b, h = collect_all(paquete)
        datas += d
        binaries += b
        hiddenimports += h
    for paquete in PAQUETES_CON_SUBMODULOS:
        hiddenimports += collect_submodules(paquete)
    print(f"Módulos de Python que usa el código del proyecto: "
          f"{', '.join(m for m in modulos if m.split('.')[0] in sys.stdlib_module_names)}")
    print(f"Librerías de terceros que usa el código del proyecto: "
          f"{', '.join(m for m in modulos if m.split('.')[0] not in sys.stdlib_module_names)}")

    a = Analysis(
        ["lanzador.py"],
        pathex=[str(PROYECTO)],
        binaries=binaries,
        datas=datas,
        hiddenimports=sorted(set(hiddenimports)),
        hookspath=[],
        # Solo el motor de gráficas sin ventana de matplotlib (Agg): así no se mete Qt.
        hooksconfig={"matplotlib": {"backends": ["Agg"]}},
        runtime_hooks=[],
        # tkinter sí entra desde el 27/11/2026: lo usa la ventana de carga (ventana_carga/,
        # que entra sola porque lanzador.py la importa). Antes se excluía.
        excludes=[],
        noarchive=False,
        optimize=0,
    )
    pyz = PYZ(a.pure)
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="Inversiones",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,          # sin compresión UPX: algunos antivirus la marcan como sospechosa
        # Sin ventana negra (27/11/2026): el avance se ve en la ventana de carga. Con
        # Windows Terminal como terminal predeterminada, la ventana negra no se podía
        # esconder. Las etapas mandan su texto por tuberías al lanzador, así que no la
        # necesitan; si la ventana de carga no abre, el lanzador abre una ventana negra
        # propia (abrir_consola_propia) para el modo de texto.
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
    )
    coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, upx_exclude=[],
                   name="Inversiones")
finally:
    SECRETOS.unlink(missing_ok=True)   # los tokens ya van dentro del .exe
    print("secretos.py borrado de la carpeta del proyecto.")
