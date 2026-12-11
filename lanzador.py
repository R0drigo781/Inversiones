"""
LANZADOR DEL PROYECTO: punto de entrada del ejecutable Inversiones.exe
=====================================================================
Es el programa que corre al dar doble clic en Inversiones.exe. Hace todo el
proyecto en orden y al final abre el tablero (fase 4 del plan del ejecutable,
25/11/2026):

  Paso 1. Extracción: descarga de internet lo que falta (la primera vez, todo).
  Paso 2. Limpieza.   } solo si cambió algún archivo de data/crudo/ desde la
  Paso 3. Análisis.   } última vez que se procesó
  Paso 4. Carga a MongoDB Atlas: solo si cambiaron los resultados que van a la base.
  Paso 5. Tablero en el navegador.

Cómo decide qué hacer:
  - La extracción escribe data/registro_descargas.json con la huella md5 de cada
    archivo de data/crudo/. Si son las mismas que se procesaron la última vez
    (data/carga_completa.json), se saltan la limpieza y el análisis.
  - Si la huella de los archivos que van a Atlas (los 12 CSV y conclusiones.json)
    es la misma que se subió la última vez, no se vuelve a subir (ahorra 3-5 min).
    resumen_limpieza.json no cuenta: sus "filas leídas" crecen cada semana con
    los datos nuevos del año en curso aunque los resultados no cambien. Se sube
    junto con los demás cuando sí hay que subir.
    Antes de saltarse la carga se le pregunta a Atlas qué tiene (que_tiene_atlas(),
    26/11/2026, fase M4): el documento "carga" de metadatos trae la huella de cada
    archivo subido. Si no está (alguien vació la base, por ejemplo antes de entregar
    el proyecto) o sus huellas son otras (otra versión del programa, como la anual,
    u otra computadora subió otros resultados), se vuelve a subir aunque la memoria
    diga que ya se subió. Si no se puede preguntar, se confía en la memoria.
  - Si una página no responde, el aviso dice cuál (página, dirección, qué datos
    trae y por qué falló), con la información que la extracción deja en
    data/registro_descargas.json (25/11/2026, fase 7):
      - si ya hay datos guardados, se usan y se avisa;
      - si es la primera vez, no hay de dónde sacarlos: se explica qué página
        falló y si parece que no hay internet (ninguna respondió) o que esa
        página está caída (las demás sí respondieron), y no se abre el tablero.
  - Si la carga a Atlas falla y Atlas no tiene estos datos (la primera vez, si la
    base se vació o si tiene los de otra versión), se explica el motivo y el
    tablero se abre con los resultados de esta computadora, con un aviso en cada
    página (desde el 26/11/2026; antes no se abría). Si la red bloquea
    Atlas (puerto 27017, pasa en redes de escuelas y empresas), el mensaje lo dice
    y no se reintenta.
  - La extracción y la carga se intentan hasta 3 veces, con 1 minuto de espera.
    Si Yahoo se corta a la mitad y quedan empresas sin ningún precio (la primera
    vez no hay datos guardados), la extracción termina con 1 (30/11/2026): cada
    reintento pide solo las que faltan, y si no se completan no se analiza una
    parte de las empresas. La siguiente vez que se abra, la descarga se anuncia
    larga (motivo_descarga_larga()) porque vuelve a pedir esas empresas.

data/carga_completa.json (la memoria del lanzador):
  - huellas_crudo_procesado y fecha_proceso: el crudo con el que se hicieron la
    última limpieza y el último análisis que salieron bien.
  - huellas_atlas y fecha_carga: los resultados que se subieron a Atlas la
    última vez que la carga salió bien.

Cada etapa corre en su propio proceso ("Inversiones.exe --etapa limpieza"),
porque las carpetas repiten nombres de módulo (herramientas.py, reporte.py y
main.py) y no pueden convivir en el mismo proceso. Su salida se ve en esta
ventana y se guarda en data/ultima_ejecucion.txt (la de la vez anterior queda
en data/ejecucion_anterior.txt), para revisar después si algo falló.

Mientras trabaja, le pide a Windows que no suspenda la computadora por
inactividad (la primera vez tarda unos 20 minutos). Si se cierra la tapa de una
laptop, Windows sí la suspende.

Cómo abre el tablero:
  Fuera del .exe el tablero se abre con "python -m streamlit run tablero/app.py".
  Dentro del .exe no hay comando "streamlit", así que se arranca desde Python
  con streamlit.web.bootstrap. Las opciones de .streamlit/config.toml se ponen
  aquí en el código (OPCIONES_STREAMLIT), porque el .exe puede correr desde
  cualquier carpeta y no encontraría ese archivo.

Carpetas:
  - CARPETA_PROGRAMA: donde está el código del proyecto. Dentro del .exe es la
    carpeta _internal/ (sys._MEIPASS); fuera, la carpeta del proyecto.
  - CARPETA_PROYECTO: donde van data/ y el .env. Dentro del .exe, la carpeta
    del .exe; fuera, la del proyecto (igual que en cada etapa).

Ventana de carga (27/11/2026), para ver el avance con una barra de progreso y un mensaje
por etapa:
  - Lo que se ve es la ventana de la carpeta ventana_carga/ (tkinter): los 5 pasos con su
    ícono, la barra de progreso, el mensaje de lo que está haciendo, los avisos y errores
    en recuadros de color y "Ver detalles" con el texto de siempre.
  - Los pasos corren en un hilo aparte (trabajo_con_ventana). Lo importante se avisa con
    senal(tipo, ...) y todo lo que se imprime llega también a la ventana, a la bitácora y
    a la salida normal (así las pruebas siguen leyendo "Tablero listo en ...").
  - Streamlit necesita el hilo principal, que ahora es de la ventana, así que el tablero
    corre en su propio proceso ("Inversiones.exe --tablero 8501"). Al cerrar la ventana se
    cierran las etapas y el tablero que sigan corriendo (detener_todo).
  - El .exe se construye sin ventana negra (console=False en inversiones.spec): con
    Windows Terminal como terminal predeterminada no se podía esconder. Las etapas mandan
    su texto por tuberías, así que no la necesitan.
  - Si la ventana no se puede abrir (sin tkinter, por ejemplo), se usa el modo de texto de
    siempre; dentro del .exe abre una ventana negra propia para eso (abrir_consola_propia).

Para probarlo sin construir el .exe, desde la carpeta del proyecto:
  .venv\\Scripts\\python lanzador.py
Variables de entorno para pruebas:
  INVERSIONES_SIN_VENTANA=1        modo de texto, sin la ventana de carga (como antes del 27/11).
  INVERSIONES_SIN_NAVEGADOR=1      no abre el navegador.
  INVERSIONES_SIN_PAUSA=1          si algo sale mal, no espera Enter (ni a que se cierre la
                                   ventana de carga: se cierra sola a los 3 s).
  INVERSIONES_ESPERA_REINTENTO=5   segundos entre reintentos (normal: 60).
  INVERSIONES_PRUEBA_FALLA=<etapa> simula que esa etapa falla (extraccion,
                                   limpieza, analisis o carga), sin correrla.
"""
import ctypes
import hashlib
import io
import json
import os
import runpy
import socket
import subprocess
import sys
import textwrap
import threading
import time
import traceback
import urllib.request
import webbrowser
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import NamedTuple

CONGELADO = getattr(sys, "frozen", False)
if CONGELADO:
    CARPETA_PROGRAMA = Path(sys._MEIPASS)                   # _internal/ junto a Inversiones.exe
    CARPETA_PROYECTO = Path(sys.executable).resolve().parent
else:
    CARPETA_PROGRAMA = Path(__file__).resolve().parent
    CARPETA_PROYECTO = CARPETA_PROGRAMA
APP_TABLERO = CARPETA_PROGRAMA / "tablero" / "app.py"
CARPETA_DATA = CARPETA_PROYECTO / "data"
REGISTRO_DESCARGAS = CARPETA_DATA / "registro_descargas.json"  # lo escribe la extracción
ESTADO = CARPETA_DATA / "carga_completa.json"                   # lo escribe este lanzador
BITACORA = CARPETA_DATA / "ultima_ejecucion.txt"
BITACORA_ANTERIOR = CARPETA_DATA / "ejecucion_anterior.txt"
# Archivo crudo de Yahoo: si no existe, es la primera descarga (la más larga).
CRUDO_YAHOO = CARPETA_DATA / "crudo" / "generales" / "yahoo_precios_mensuales.csv"

# Etapas: nombre -> (carpeta con su main.py, qué hace)
ETAPAS = {
    "extraccion": ("extraccion", "Descargar los datos de internet"),
    "limpieza": ("Transformacion/limpieza", "Limpiar los datos"),
    "analisis": ("Transformacion/analisis", "Analizar las inversiones"),
    "carga": ("basedatos", "Subir los resultados a MongoDB Atlas"),
}
TOTAL_PASOS = 5
INTENTOS = 3                                                    # decidido el 24/11: 3 intentos
ESPERA_REINTENTO_S = int(os.getenv("INVERSIONES_ESPERA_REINTENTO", "60"))  # de 1 minuto
# Así empiezan los renglones de problema de las etapas (extracción y basedatos/main.py).
# correr_etapa() regresa el último, para explicar en el mensaje final por qué falló.
SENALES_PROBLEMA = ("Problema:", "respondió con un error")
# Igual a basedatos/herramientas.MARCA_RED: el mensaje de una red que bloquea Atlas. Con esa
# red no tiene caso reintentar la carga. (No se importa de basedatos/: cada etapa corre en su
# propio proceso, porque las carpetas repiten nombres de módulo.)
MARCA_RED = "Esta red no permite conectarse a MongoDB Atlas"

PUERTO_PREFERIDO = 8501      # el mismo que usa abrir_tablero.bat
ESPERA_MAXIMA_S = 90         # tiempo máximo para que el tablero responda antes de abrir el navegador
# Las mismas opciones de .streamlit/config.toml, más las que necesita el .exe.
OPCIONES_STREAMLIT = {
    "server.headless": True,              # no pide correo ni abre el navegador por su cuenta
    "server.address": "localhost",        # solo esta computadora: así Windows no pide permiso de red
    "server.fileWatcherType": "none",     # el código del .exe no cambia; no hace falta vigilarlo
    "global.developmentMode": False,      # dentro del .exe Streamlit cree que está en desarrollo
    "browser.gatherUsageStats": False,    # no envía estadísticas de uso a Streamlit
    "client.toolbarMode": "viewer",       # oculta el botón "Deploy" y el menú de programador
    "theme.base": "light",
    "theme.primaryColor": "#2a78d6",      # azul de la paleta del proyecto
}
LINEA = "═" * 62
# Ventana de carga (27/11/2026). INTERFAZ es la VentanaCarga mientras está abierta (None en el
# modo de texto). PROCESOS: las etapas y el tablero que están corriendo, para cerrarlos si se
# cierra la ventana.
INTERFAZ = None
PROCESOS = set()
SIN_VENTANA_NUEVA = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # que taskkill no abra ventana negra


def senal(tipo, **datos):
    """Avisa algo a la ventana de carga (ver ventana_carga/avance.py). Sin ventana, no hace nada."""
    if INTERFAZ is not None:
        INTERFAZ.recibir(tipo, datos)


def saltar(numeros, detalle):
    """Marca en la ventana los pasos que no hicieron falta (o que se saltaron)."""
    for numero in numeros:
        senal("fin_paso", numero=numero, resultado="saltado", detalle=detalle)


# ----------------------------------------------------------------------
# Modo "--etapa": corre una sola etapa dentro de este proceso
# ----------------------------------------------------------------------
def correr_etapa_aqui(nombre):
    """Corre extraccion/main.py (u otra etapa) en este proceso y devuelve su código (0 o 1).

    Lo usa el propio lanzador: "Inversiones.exe --etapa limpieza" (dentro del .exe)
    o "python lanzador.py --etapa limpieza" (fuera). Cada etapa termina con
    sys.exit(main()), así que se atrapa SystemExit para leer su código.
    """
    # line_buffering: cada renglón sale al momento, para que el avance se vea en vivo.
    # Las etapas vuelven a cambiar la codificación, pero eso conserva line_buffering.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    sys.stderr.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    if nombre not in ETAPAS:
        print(f"Etapa desconocida: {nombre}. Opciones: {', '.join(ETAPAS)}")
        return 1
    if os.getenv("INVERSIONES_PRUEBA_FALLA") == nombre:
        print(f"(Prueba) Falla simulada de la etapa '{nombre}'.")
        return 1
    carpeta = CARPETA_PROGRAMA / ETAPAS[nombre][0]
    principal = carpeta / "main.py"
    sys.path.insert(0, str(carpeta))   # para que main.py encuentre sus módulos (herramientas, ...)
    sys.argv = [str(principal)]
    try:
        runpy.run_path(str(principal), run_name="__main__")
    except SystemExit as salida:
        if salida.code is None:
            return 0
        if isinstance(salida.code, int):
            return salida.code
        print(salida.code)
        return 1
    except Exception:  # un error que la etapa no esperaba: se muestra completo y da 1
        traceback.print_exc()
        print(f"\nERROR inesperado en la etapa '{nombre}'.")
        return 1
    return 0


# ----------------------------------------------------------------------
# Ventana, bitácora y avisos
# ----------------------------------------------------------------------
class Bitacora(io.TextIOBase):
    """Escribe lo mismo en la ventana negra (o la salida normal), en data/ultima_ejecucion.txt y,
    si hay ventana de carga, en su "Ver detalles" (oyente, desde el 27/11/2026)."""

    def __init__(self, consola, archivo, oyente=None):
        """consola: la salida de antes; archivo: la bitácora abierta; oyente: una función que
        recibe cada texto (la ventana de carga) o None."""
        super().__init__()
        self.consola = consola
        self.archivo = archivo
        self.oyente = oyente

    @property
    def encoding(self):
        """Siempre utf-8, para los acentos y los emojis."""
        return "utf-8"

    def write(self, texto):
        """Escribe el texto en la consola, en el archivo y en el oyente. Regresa cuántos
        caracteres escribió, como cualquier archivo de texto."""
        self.consola.write(texto)
        self.archivo.write(texto)
        if self.oyente is not None:
            self.oyente(texto)
        return len(texto)

    def flush(self):
        """Vacía la consola y el archivo: cada renglón se ve y se guarda al momento."""
        self.consola.flush()
        self.archivo.flush()


def iniciar_bitacora(oyente=None):
    """Manda la salida a la ventana y a data/ultima_ejecucion.txt. Devuelve (consola, archivo)."""
    CARPETA_DATA.mkdir(parents=True, exist_ok=True)
    if BITACORA.exists():
        BITACORA.replace(BITACORA_ANTERIOR)  # se guarda la de la vez anterior
    archivo = open(BITACORA, "w", encoding="utf-8", buffering=1)  # buffering=1: renglón por renglón
    consola = sys.stdout
    sys.stdout = Bitacora(consola, archivo, oyente)
    return consola, archivo


def terminar_bitacora(consola, archivo):
    """Regresa la salida solo a la ventana y cierra el archivo."""
    sys.stdout = consola
    archivo.close()


def evitar_suspension(activar):
    """Pide a Windows que no suspenda la computadora por inactividad mientras se trabaja.

    Es lo que pasó el 25/11/2026: la computadora se quedó sola y la extracción
    estuvo 19 minutos en pausa. Al terminar se libera (activar=False).
    """
    if sys.platform != "win32":
        return
    es_continuo, es_sistema_requerido = 0x80000000, 0x00000001
    estado = es_continuo | (es_sistema_requerido if activar else 0)
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(estado))
    except (AttributeError, OSError):
        pass


def poner_titulo_ventana():
    """Título de la ventana negra (solo Windows)."""
    if sys.platform == "win32":
        try:
            ctypes.windll.kernel32.SetConsoleTitleW("Inversiones: mayor ganancia y menor riesgo")
        except (AttributeError, OSError):
            pass


def cargar_secretos():
    """Pone los tokens (BANXICO_TOKEN, MONGODB_URI) en las variables de entorno.

    Dentro del .exe vienen en secretos.py, que se genera al construirlo (fase 6)
    y va dentro del archivo comprimido del .exe. Fuera del .exe no existe y no
    hace falta: cada etapa lee el .env. Las etapas heredan las variables, y
    load_dotenv no pisa una variable que ya existe.
    """
    try:
        import secretos  # noqa: F401  (solo existe dentro del .exe)
    except ImportError:
        return
    for llave, valor in getattr(secretos, "VARIABLES", {}).items():
        os.environ.setdefault(llave, valor)


def esperar_enter():
    """Deja la ventana abierta para que se pueda leer el mensaje de error."""
    if os.getenv("INVERSIONES_SIN_PAUSA"):
        return
    try:
        input("\nPresiona Enter para cerrar esta ventana...")
    except (EOFError, OSError):  # sin teclado (por ejemplo, en las pruebas)
        pass


def duracion(segundos):
    """Texto corto de una duración: '45 s' o '3 min 12 s'."""
    segundos = int(round(segundos))
    return f"{segundos} s" if segundos < 60 else f"{segundos // 60} min {segundos % 60} s"


def fecha_legible(texto_iso):
    """'2026-11-25T09:30:00' -> '25/11/2026 09:30'."""
    try:
        return datetime.fromisoformat(texto_iso).strftime("%d/%m/%Y %H:%M")
    except (TypeError, ValueError):
        return "fecha desconocida"


def ahora():
    """Fecha y hora de esta computadora, en formato ISO."""
    return datetime.now().isoformat(timespec="seconds")


def paso(numero, texto, tiempo=None, tiempo_corto=None):
    """Encabezado de cada paso, con el tiempo aproximado.

    tiempo_corto es el que se ve en la ventana de carga ("unos 20 minutos"), sin la
    explicación larga que lleva el de la ventana negra.
    """
    print(f"\n{LINEA}\nPASO {numero} DE {TOTAL_PASOS}: {texto.upper()}")
    if tiempo:
        print(f"Tiempo aproximado: {tiempo}. No cierres esta ventana.")
    print(LINEA)
    senal("paso", numero=numero, tiempo=tiempo_corto or tiempo)


def aviso(texto):
    """Mensaje importante para la persona (no es un error que detenga todo): recuadro amarillo."""
    print(f"\n⚠️  {texto}")
    senal("aviso", texto=texto)


def error(texto):
    """Un problema que no deja seguir: recuadro rojo en la ventana de carga."""
    print(f"\n❌ {texto}")
    senal("error", texto=texto)


# ----------------------------------------------------------------------
# Memoria del lanzador y huellas
# ----------------------------------------------------------------------
def leer_json(ruta):
    """Lee un JSON; {} si no existe o está dañado."""
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def guardar_estado(estado):
    """Escribe data/carga_completa.json (con un temporal: si algo falla, queda el anterior)."""
    temporal = ESTADO.with_suffix(".tmp")
    temporal.write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding="utf-8")
    temporal.replace(ESTADO)


def archivos_para_atlas():
    """Los archivos que basedatos/ sube a Atlas, sin resumen_limpieza.json.

    Son las COLECCIONES de basedatos/herramientas.py (rendimientos_anuales,
    empresas y los 10 CSV de data/analisis/datos/) más conclusiones.json. Los CSV
    del análisis se toman con glob, así que un CSV nuevo entra solo.
    """
    datos = CARPETA_DATA / "analisis" / "datos"
    return ([CARPETA_DATA / "limpio" / "rendimientos_anuales.csv",
             CARPETA_DATA / "limpio" / "apoyo" / "empresas.csv",
             datos / "conclusiones.json"]
            + sorted(datos.glob("*.csv")))


def huellas_resultados():
    """Huella md5 de cada archivo que va a Atlas, o None si falta alguno."""
    huellas = {}
    for ruta in archivos_para_atlas():
        if not ruta.exists():
            return None
        huellas[ruta.relative_to(CARPETA_DATA).as_posix()] = hashlib.md5(ruta.read_bytes()).hexdigest()
    return huellas


def ultimo_mes_completo():
    """Primer día del último mes completo ("2026-10-01" el 25/11/2026), como en extraccion/apoyo.py."""
    return (date.today().replace(day=1) - timedelta(days=1)).replace(day=1).isoformat()


def motivo_descarga_larga():
    """Por qué la descarga tardará unos 20 min, o None si solo se baja lo nuevo (2-3 min).

    "primera": no hay precios de Yahoo guardados; "mes_nuevo": Yahoo tiene un mes nuevo y
    se vuelven a bajar las empresas; "faltantes" (30/11/2026): la vez pasada Yahoo se cortó
    y quedaron empresas sin ningún precio (empresas_sin_datos en el registro), que se piden
    ahora.
    """
    if not CRUDO_YAHOO.exists():
        return "primera"
    yahoo = leer_json(REGISTRO_DESCARGAS).get("fuentes", {}).get("yahoo_precios_mensuales", {})
    if yahoo.get("mes_completo") != ultimo_mes_completo():
        return "mes_nuevo"
    if yahoo.get("empresas_sin_datos"):
        return "faltantes"
    return None


def extraccion_larga():
    """True si la descarga tardará unos 20 min (ver motivo_descarga_larga())."""
    return motivo_descarga_larga() is not None


def tiempo_extraccion():
    """Cuánto tardará la descarga y por qué, según motivo_descarga_larga()."""
    return {
        "primera": "unos 20 minutos, porque es la primera vez y se descarga todo",
        "mes_nuevo": ("unos 20 minutos, porque Yahoo Finance ya tiene un mes nuevo y se "
                      "vuelven a descargar los precios de las empresas"),
        "faltantes": ("unos 20 minutos, porque la vez pasada Yahoo Finance dejó de responder "
                      "y se descargan los precios de las empresas que faltaron"),
    }.get(motivo_descarga_larga(), "2 a 3 minutos")


# ----------------------------------------------------------------------
# Correr las etapas
# ----------------------------------------------------------------------
def comando_propio(*argumentos):
    """Comando para correr este mismo programa en otro proceso, con esos argumentos.

    Dentro del .exe: "Inversiones.exe --etapa limpieza"; fuera: "python lanzador.py --etapa
    limpieza". Lo usan las etapas (--etapa) y el tablero (--tablero).
    """
    if CONGELADO:
        return [sys.executable, *argumentos]
    return [sys.executable, str(Path(__file__).resolve()), *argumentos]


def correr_etapa(nombre):
    """Corre una etapa en su propio proceso y muestra su salida renglón por renglón.

    Devuelve (código, problema): el código de salida (0 = bien) y el último renglón de
    problema que mostró ("" si ninguno), para explicar en el mensaje final por qué falló.
    Desde el 28/11/2026 lo regresa en lugar de guardarlo en un diccionario global.
    """
    ambiente = dict(os.environ, PYTHONIOENCODING="utf-8")
    problema = ""
    proceso = subprocess.Popen(comando_propio("--etapa", nombre), cwd=CARPETA_PROYECTO,
                               env=ambiente, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, creationflags=SIN_VENTANA_NUEVA)
    PROCESOS.add(proceso)
    try:
        for renglon in io.TextIOWrapper(proceso.stdout, encoding="utf-8", errors="replace"):
            texto = renglon.rstrip("\r\n")
            print("    " + texto)
            senal("renglon", etapa=nombre, texto=texto)  # el avance dentro del paso (ventana)
            if any(marca in texto for marca in SENALES_PROBLEMA):
                problema = texto.strip().removeprefix("Problema:").strip()
        return proceso.wait(), problema
    finally:
        PROCESOS.discard(proceso)


def correr_con_reintentos(nombre):
    """Corre una etapa hasta INTENTOS veces, esperando ESPERA_REINTENTO_S entre intentos.

    Sirve para lo que depende de internet (la extracción y la carga a Atlas).
    Devuelve (salió_bien, problema del último intento).
    """
    problema = ""
    for intento in range(1, INTENTOS + 1):
        codigo, problema = correr_etapa(nombre)
        if codigo == 0:
            return True, problema
        # Si la red bloquea Atlas (basedatos lo diagnostica, 26/11/2026), esperar no sirve.
        if nombre == "carga" and MARCA_RED in problema:
            print("\n   No tiene caso reintentar: esta red no deja conectarse a MongoDB Atlas.")
            return False, problema
        if intento < INTENTOS:
            print(f"\n⏳ No salió bien (intento {intento} de {INTENTOS}). Se vuelve a intentar "
                  f"en {duracion(ESPERA_REINTENTO_S)}...")
            senal("reintento", etapa=nombre, intento=intento, total=INTENTOS,
                  espera_s=ESPERA_REINTENTO_S)
            time.sleep(ESPERA_REINTENTO_S)
    return False, problema


# ----------------------------------------------------------------------
# Qué página falló y si Atlas tiene los datos (25/11/2026, fase 7)
# ----------------------------------------------------------------------
def motivo_corto(problema):
    """La primera frase de un problema, sin el consejo y en minúscula.

    "No se pudo conectar. Revisa tu conexión a internet." -> "no se pudo conectar"
    """
    frase = (problema or "No respondió").split(". ")[0].strip().rstrip(".")
    return frase[:1].lower() + frase[1:]


def paginas_con_problema(registro, desde, sin_datos=None):
    """Un renglón por cada página que falló en la descarga que empezó en `desde` (ISO).

    "• Damodaran, Universidad de Nueva York (pages.stern.nyu.edu), que trae los bonos
    del gobierno de EE. UU., el S&P 500, …: no se pudo conectar."
    Junta las fuentes de una misma página (Banxico, Damodaran y FRED tienen dos; Yahoo,
    tres). Solo cuentan las fuentes revisadas desde `desde`: si la extracción no escribió
    el registro en esta descarga, no se sabe qué falló y la lista sale vacía.
    sin_datos (26/11/2026): True, solo las fuentes que se quedaron sin datos; False, solo
    las que usan datos guardados; None, todas.
    """
    grupos = {}  # (página, dirección) -> qué trae, motivos y fechas de sus datos guardados
    for nombre, datos in registro.get("fuentes", {}).items():
        if datos.get("revisado", "") < desde:
            continue
        resultado = datos.get("resultado")
        if sin_datos is not None and (resultado == "sin datos") != sin_datos:
            continue
        parcial = datos.get("respaldo_parcial") or []
        if resultado in ("sin datos", "respaldo"):
            motivo = motivo_corto(datos.get("problema"))
        elif parcial and nombre == "wikipedia_empresas":
            motivo = f"no respondió para {', '.join(parcial)} (se usan las listas guardadas)"
        elif parcial:  # Yahoo: "3 empresas sin actualizar porque no hubo conexión con Yahoo"
            motivo = f"{', '.join(parcial)}; se pedirán la próxima vez"
        else:
            continue
        grupo = grupos.setdefault((datos.get("pagina") or nombre, datos.get("direccion") or ""),
                                  {"trae": [], "motivos": [], "resultados": [], "fechas": []})
        if datos.get("contenido"):
            grupo["trae"].append(datos["contenido"])
        if motivo not in grupo["motivos"]:
            grupo["motivos"].append(motivo)
        grupo["resultados"].append(resultado if resultado in ("sin datos", "respaldo") else "parcial")
        if resultado == "respaldo" and datos.get("ultima_revision_buena"):
            grupo["fechas"].append(datos["ultima_revision_buena"])
    renglones = []
    for (pagina, direccion), grupo in grupos.items():
        donde = f"{pagina} ({direccion})" if direccion else pagina
        trae = f", que trae {', '.join(grupo['trae'])}" if grupo["trae"] else ""
        motivos = "; ".join(grupo["motivos"])
        # La fecha de los datos guardados, solo si todo lo de esa página usa su respaldo.
        if grupo["fechas"] and set(grupo["resultados"]) == {"respaldo"}:
            motivos += f" (se usan sus datos del {fecha_legible(min(grupo['fechas']))})"
        renglones.append(f"• {donde}{trae}: {motivos}.")
    return renglones


def hubo_internet(registro, desde):
    """True si en la descarga que empezó en `desde` respondió alguna página de las que se
    consultan siempre. Yahoo no cuenta: dentro del mismo mes no se le pregunta nada."""
    return any(datos.get("revisado", "") >= desde
               and datos.get("resultado") in ("nuevo", "sin cambios")
               and not datos.get("respaldo_parcial")
               for nombre, datos in registro.get("fuentes", {}).items()
               if not nombre.startswith("yahoo"))


def mostrar_renglones(renglones, sangria="   "):
    """Imprime cada renglón (una viñeta "• …") cortado a un ancho cómodo, con sangría.

    En la ventana de carga, cada renglón se agrega al último aviso o error.
    """
    for renglon in renglones:
        print(textwrap.fill(renglon, width=92, initial_indent=sangria,
                            subsequent_indent=sangria + "  "))
        senal("detalle", texto=renglon)


def parrafo(texto, sangria="   "):
    """Imprime un párrafo cortado a un ancho cómodo, con la misma sangría en cada renglón.

    En la ventana de carga, se agrega al último aviso o error.
    """
    print(textwrap.fill(texto, width=92, initial_indent=sangria, subsequent_indent=sangria))
    senal("detalle", texto=texto)


def explicar_primera_descarga_fallida(registro, desde):
    """La primera vez, por qué no se pudo seguir: qué página falló y si parece que no hay
    internet (ninguna respondió) o que esa página está caída (las demás sí respondieron)."""
    problemas = paginas_con_problema(registro, desde)
    if not problemas:  # la extracción no llegó a decir qué falló
        parrafo("La primera vez se necesita internet para descargar todo. Revisa la conexión y "
                "vuelve a abrir el programa.")
        return
    varias = len(problemas) > 1
    parrafo("Estas páginas no respondieron:" if varias else "Esta página no respondió:")
    mostrar_renglones(problemas, sangria="     ")
    if hubo_internet(registro, desde):
        parrafo("Las demás páginas sí respondieron, así que el internet funciona: "
                + ("esas páginas están caídas o tienen problemas. " if varias
                   else "esa página está caída o tiene problemas. ")
                + "La primera vez se necesitan todas para armar los resultados. "
                  "Vuelve a abrir el programa más tarde.")
    else:
        parrafo("Ninguna página respondió: revisa la conexión a internet y vuelve a abrir "
                "el programa.")


def valor_secreto(llave):
    """Un token: del ambiente (dentro del .exe lo pone cargar_secretos) o del .env (fuera)."""
    if os.environ.get(llave):
        return os.environ[llave]
    try:
        from dotenv import dotenv_values
        return dotenv_values(CARPETA_PROYECTO / ".env").get(llave)
    except (ImportError, OSError, ValueError):  # sin python-dotenv o con un .env ilegible
        return None


def que_tiene_atlas(huellas, documento="carga"):
    """¿Qué resultados tiene Atlas? "estos", "otros", "nada" o None.

    Se lee el documento "carga" de metadatos, que basedatos escribe al final de cada
    carga completa y comprobada, con la huella de cada archivo subido (26/11/2026):
      - "estos": está y sus huellas son las de `huellas` (los archivos de aquí);
      - "otros": está, pero con otras huellas o sin ellas (otra versión del programa,
        como la anual, u otra computadora con otros resultados);
      - "nada": Atlas respondió, pero no tiene la carga (alguien vació la base);
      - None: no se pudo preguntar (sin internet o sin MONGODB_URI): se confía en la memoria.
    `documento` solo cambia en las pruebas (un _id que no existe da "nada" sin borrar
    nada). Nunca se imprime la cadena de conexión.
    """
    uri = valor_secreto("MONGODB_URI")
    if not uri:
        return None
    # Se importa aquí porque solo hace falta en este paso (pymongo tarda en cargar).
    from pymongo import MongoClient
    from pymongo.errors import PyMongoError
    # La primera conexión a Atlas a veces falla (ServerSelectionTimeoutError, también el
    # 25/11 en esta revisión): se intenta 2 veces, como en basedatos y en el tablero.
    for _ in range(2):
        try:
            cliente = MongoClient(uri, serverSelectionTimeoutMS=10_000, socketTimeoutMS=20_000)
            try:
                base = cliente[valor_secreto("MONGODB_BD") or "inversiones_u5"]
                carga = base["metadatos"].find_one({"_id": documento},
                                                   {"huellas_resultados": 1})
                if carga is None:
                    return "nada"
                return "estos" if carga.get("huellas_resultados") == huellas else "otros"
            finally:
                cliente.close()
        # Solo los errores de Atlas (sin red, DNS o contraseña: pymongo los da como
        # PyMongoError). Un error del propio programa ya no se esconde aquí (28/11/2026).
        except PyMongoError:
            continue
    return None


# ----------------------------------------------------------------------
# Pasos 1 a 4 (desde el 28/11/2026 cada paso es una función; antes era una sola de 172 líneas)
# ----------------------------------------------------------------------
class TerminarAntes(Exception):
    """Un paso no se completó y ya no tiene caso seguir con los demás.

    abrir_tablero: True si el tablero puede abrirse con los datos de la última carga;
    False si todavía no hay nada que mostrar (por ejemplo, la primera vez sin internet).
    """

    def __init__(self, abrir_tablero):
        """Guarda si el tablero puede abrirse con los datos de la última carga."""
        super().__init__()
        self.abrir_tablero = abrir_tablero


class ResultadoCarga(NamedTuple):
    """Cómo terminó el paso 4 (la carga a MongoDB Atlas)."""
    resumen: str      # lo que dice el RESUMEN del final
    sin_base: bool    # falló y Atlas no tiene estos datos: el tablero usa los de esta computadora
    problema: str     # por qué falló ("" si salió bien o no hizo falta)


def hubo_carga(estado):
    """True si alguna vez se subieron los resultados a Atlas desde esta computadora."""
    return bool(estado.get("fecha_carga"))


def anotar_en_memoria(**cambios):
    """Agrega o cambia datos de data/carga_completa.json (la memoria del lanzador).

    Lee la memoria del archivo, le aplica los cambios y la guarda (con un temporal). Así
    cada paso anota lo suyo sin modificar el diccionario `estado` que reciben los demás.
    """
    guardar_estado({**leer_json(ESTADO), **cambios})


def anunciar_inicio(estado, larga):
    """Primeras líneas: qué se va a descargar y cuándo fue la última carga a Atlas.

    Desde el 28/11/2026 la ventana negra dice lo mismo que la ventana de carga (antes decía
    "solo se baja lo nuevo" aunque Yahoo tuviera un mes nuevo).
    """
    motivo = motivo_descarga_larga() if larga else None
    if motivo == "primera":
        texto_inicio = "Primera vez: se descarga todo de internet. En total tarda unos 25 minutos."
    elif motivo == "faltantes":
        texto_inicio = ("Ya hay datos descargados, pero la vez pasada Yahoo Finance dejó de "
                        "responder: se descargan los precios de las empresas que faltaron "
                        "(unos 20 minutos).")
    elif larga:
        texto_inicio = ("Ya hay datos descargados, pero Yahoo Finance tiene un mes nuevo: se "
                        "vuelven a bajar los precios de las empresas (unos 20 minutos).")
    else:
        texto_inicio = "Ya hay datos descargados: solo se baja lo nuevo."
    print(texto_inicio)
    if hubo_carga(estado):
        fecha = fecha_legible(estado["fecha_carga"])
        print(f"Última carga a MongoDB Atlas desde esta computadora: {fecha}.")
        texto_inicio += f" Última carga a MongoDB Atlas: {fecha}."
    senal("inicio", larga=larga, texto=texto_inicio)


def avisar_paginas_caidas(registro, desde):
    """Después de una descarga que salió bien, avisa qué páginas no respondieron.

    Las que tienen datos guardados los usan. Las que no (desde el 26/11/2026 solo puede
    pasar con Damodaran, que solo sirve para comprobar) se dejan fuera.
    """
    con_guardados = paginas_con_problema(registro, desde, sin_datos=False)
    sin_guardados = paginas_con_problema(registro, desde, sin_datos=True)
    senal("fin_paso", numero=1, resultado="aviso" if con_guardados or sin_guardados else "listo")
    if con_guardados:
        aviso("Estas páginas no respondieron; se usan sus datos guardados:"
              if len(con_guardados) > 1 else
              "Esta página no respondió; se usan sus datos guardados:")
        mostrar_renglones(con_guardados)
    if sin_guardados:
        aviso("Esta página no respondió y no hay datos guardados de ella; se siguió sin "
              "ella porque solo sirve para comprobar los resultados:")
        mostrar_renglones(sin_guardados)


def paso_descarga(estado, larga):
    """Paso 1: descarga lo nuevo (hasta 3 intentos) y avisa qué páginas no respondieron.

    Devuelve (descargo, registro, resumen): si la extracción salió bien, lo que anotó en
    data/registro_descargas.json y su línea del RESUMEN. Si falla y nunca ha habido una
    carga, explica qué página falló y lanza TerminarAntes: no hay datos que mostrar.
    """
    paso(1, ETAPAS["extraccion"][1], tiempo_extraccion(),
         "unos 20 minutos" if larga else "2 a 3 minutos")
    inicio = time.time()
    empezo = ahora()  # las fuentes revisadas desde aquí son de esta descarga
    descargo, _ = correr_con_reintentos("extraccion")
    registro = leer_json(REGISTRO_DESCARGAS)
    if descargo:
        resumen = f"✅ {duracion(time.time() - inicio)}"
        avisar_paginas_caidas(registro, empezo)
        return True, registro, resumen
    if not hubo_carga(estado):
        senal("fin_paso", numero=1, resultado="error")
        error(f"No se pudieron descargar todos los datos después de {INTENTOS} intentos.")
        explicar_primera_descarga_fallida(registro, empezo)
        print(f"   El detalle quedó en {BITACORA}.")
        raise TerminarAntes(abrir_tablero=False)
    senal("fin_paso", numero=1, resultado="aviso", detalle="falló; se usan los datos guardados")
    aviso(f"No se pudieron descargar los datos después de {INTENTOS} intentos. "
          f"Se usan los de la última carga ({fecha_legible(estado['fecha_carga'])}).")
    mostrar_renglones(paginas_con_problema(registro, empezo))
    return False, registro, "⚠️ falló; se usan los datos guardados"


def detener_por_etapa(numero, nombre, estado):
    """La limpieza o el análisis no se completó: lo avisa y lanza TerminarAntes.

    Con una carga anterior, el tablero se abre con esos datos; sin ella, no hay qué mostrar.
    """
    if hubo_carga(estado):
        senal("fin_paso", numero=numero, resultado="aviso", detalle="no se completó")
        saltar(range(numero + 1, 5), "se usa la última carga")
        aviso(f"La etapa de {nombre} no se completó. El tablero muestra los datos "
              f"de la última carga ({fecha_legible(estado['fecha_carga'])}).")
        raise TerminarAntes(abrir_tablero=True)
    senal("fin_paso", numero=numero, resultado="error")
    error(f"La etapa de {nombre} no se completó y todavía no hay datos en "
          f"MongoDB Atlas. El detalle quedó en {BITACORA}.")
    raise TerminarAntes(abrir_tablero=False)


def pasos_limpieza_y_analisis(estado, descargo, registro):
    """Pasos 2 y 3: limpia y analiza, solo si llegaron datos nuevos desde la última vez.

    "Datos nuevos" = la huella del crudo (registro["huellas_crudo"]) no es la que se
    procesó la última vez, o faltan resultados. Devuelve las líneas del RESUMEN.
    """
    huellas_crudo = registro.get("huellas_crudo")
    falta_procesar = descargo and (huellas_resultados() is None
                                   or huellas_crudo != estado.get("huellas_crudo_procesado"))
    if not falta_procesar:
        print(f"\n{LINEA}\nPASOS 2 Y 3 DE {TOTAL_PASOS}: LIMPIAR Y ANALIZAR")
        if descargo:
            print("No hace falta: no hay datos nuevos desde el último análisis "
                  f"({fecha_legible(estado.get('fecha_proceso'))}).")
        else:
            print("Se saltan porque la descarga no se completó.")
        print(LINEA)
        saltar((2, 3), "no hizo falta: no hay datos nuevos" if descargo
               else "se saltó: la descarga no se completó")
        return [("Limpieza y análisis", "— sin datos nuevos" if descargo else "— se saltaron")]

    resumen = []
    for numero, nombre, titulo, tiempo in ((2, "limpieza", "Limpieza", "15 segundos"),
                                           (3, "analisis", "Análisis", "1 minuto")):
        paso(numero, ETAPAS[nombre][1], tiempo)
        inicio = time.time()
        codigo, _ = correr_etapa(nombre)
        if codigo != 0:
            detener_por_etapa(numero, nombre, estado)
        resumen.append((titulo, f"✅ {duracion(time.time() - inicio)}"))
        senal("fin_paso", numero=numero, resultado="listo")
    anotar_en_memoria(huellas_crudo_procesado=huellas_crudo, fecha_proceso=ahora())
    return resumen


def avisar_tablero_sin_atlas(problema):
    """Le dice al tablero que Atlas no tiene estos resultados, para que lo avise en cada página.

    Va en la variable de ambiente INVERSIONES_SIN_ATLAS (con el motivo): el tablero corre
    en otro proceso, que hereda el ambiente (en el modo de texto lo lee al arrancar).
    """
    os.environ["INVERSIONES_SIN_ATLAS"] = problema[:300]


def paso_carga(estado):
    """Paso 4: sube los resultados a MongoDB Atlas, solo si Atlas no los tiene ya.

    La memoria dice si ya se subieron; se confirma con Atlas (que_tiene_atlas), por si
    alguien vació la base (por ejemplo, antes de entregar el proyecto) o subió otros
    resultados encima (otra versión, como la anual, u otra computadora). Devuelve un
    ResultadoCarga. Si faltan los archivos de resultados, lanza TerminarAntes.
    """
    resultados = huellas_resultados()
    if resultados is None:
        if hubo_carga(estado):
            senal("fin_paso", numero=4, resultado="aviso", detalle="se usa la última carga")
            aviso("Faltan archivos de resultados; el tablero muestra los datos de la última carga.")
            raise TerminarAntes(abrir_tablero=True)
        senal("fin_paso", numero=4, resultado="error")
        error("Faltan los archivos de resultados y todavía no hay datos en MongoDB Atlas.")
        raise TerminarAntes(abrir_tablero=False)

    misma_carga = resultados == estado.get("huellas_atlas")
    en_atlas = que_tiene_atlas(resultados) if misma_carga else None
    subir_otra_vez = en_atlas in ("nada", "otros")
    if misma_carga and not subir_otra_vez:
        print(f"\n{LINEA}\nPASO 4 DE {TOTAL_PASOS}: SUBIR LOS RESULTADOS A MONGODB ATLAS")
        print(f"No hace falta: Atlas ya tiene estos mismos resultados (carga del "
              f"{fecha_legible(estado.get('fecha_carga'))}).")
        print(LINEA)
        saltar((4,), "no hizo falta: Atlas ya los tiene")
        return ResultadoCarga("— ya tenía estos resultados", sin_base=False, problema="")

    if en_atlas == "nada":
        print("\nMongoDB Atlas respondió, pero ya no tiene los resultados (¿se vació la "
              "base?): se vuelven a subir.")
    elif en_atlas == "otros":
        print("\nMongoDB Atlas tiene otros resultados (de otra versión del programa o de "
              "otra computadora): se suben los de esta computadora.")
    paso(4, ETAPAS["carga"][1], "3 a 5 minutos")
    inicio = time.time()
    subio, problema = correr_con_reintentos("carga")
    if subio:
        anotar_en_memoria(huellas_atlas=resultados, fecha_carga=ahora())
        resumen = f"✅ {duracion(time.time() - inicio)}"
        senal("fin_paso", numero=4, resultado="listo")
        return ResultadoCarga(resumen, sin_base=False, problema="")

    # Si Atlas no responde, el tablero usa los datos de esta computadora y lo avisa.
    avisar_tablero_sin_atlas(problema)
    if hubo_carga(estado) and not subir_otra_vez:
        senal("fin_paso", numero=4, resultado="aviso", detalle="falló")
        if MARCA_RED in problema:
            # La red bloquea Atlas: el tablero tampoco podrá leerlo y usará los datos de aquí.
            aviso("No se pudieron subir los resultados nuevos a MongoDB Atlas: "
                  f"{problema[:300]} El tablero se abre con los resultados de esta computadora.")
        else:
            aviso(f"No se pudieron subir los resultados nuevos a MongoDB Atlas. El tablero "
                  f"muestra los de la última carga ({fecha_legible(estado['fecha_carga'])}). "
                  "Vuelve a abrir el programa más tarde para subirlos.")
        return ResultadoCarga("⚠️ falló", sin_base=False, problema=problema)
    # Plan B (26/11/2026): antes no se abría el tablero; ahora se abre con los
    # resultados de esta computadora y se explica por qué (por ejemplo, una red que bloquea
    # Atlas). El tablero también muestra el aviso en cada página.
    senal("fin_paso", numero=4, resultado="aviso",
          detalle="falló: se usan los datos de esta computadora")
    return ResultadoCarga("❌ falló: se usan los datos de esta computadora", sin_base=True,
                          problema=problema)


def mostrar_resumen(resumen, carga):
    """Imprime el RESUMEN de los pasos 1 a 4 y, si la carga falló sin datos en Atlas, el plan B."""
    print(f"\n{LINEA}\nRESUMEN")
    for nombre, resultado in resumen:
        print(f"  {nombre:<22} {resultado}")
    print(LINEA)
    if carga.sin_base:  # plan B (26/11/2026): el tablero se abre con los datos de esta computadora
        aviso("No se pudieron subir los resultados a MongoDB Atlas (mongodb.net).")
        if carga.problema:
            mostrar_renglones([f"Motivo: {carga.problema[:300]}"])
        parrafo("El tablero se abre de todos modos, con los resultados calculados en esta "
                "computadora: son los mismos que se suben a la base de datos. Cuando estés en "
                "una red que lo permita, vuelve a abrir el programa y se suben solos (no se "
                "vuelve a descargar todo).")
        print(f"   El detalle quedó en {BITACORA}.")


def preparar_datos():
    """Pasos 1 a 4. Devuelve True si se puede abrir el tablero y False si no.

    Cada paso es una función que regresa su línea del RESUMEN. Si un paso ya no deja
    seguir, lanza TerminarAntes, que dice si el tablero puede abrirse con la última carga.
    """
    estado = leer_json(ESTADO)
    larga = extraccion_larga()
    anunciar_inicio(estado, larga)
    try:
        descargo, registro, resumen_descarga = paso_descarga(estado, larga)
        resumen = [("Descarga", resumen_descarga)]
        resumen += pasos_limpieza_y_analisis(estado, descargo, registro)
        carga = paso_carga(estado)
    except TerminarAntes as fin:
        return fin.abrir_tablero
    mostrar_resumen(resumen + [("Carga a Atlas", carga.resumen)], carga)
    return True


# ----------------------------------------------------------------------
# Tablero
# ----------------------------------------------------------------------
def puerto_libre(preferido):
    """Devuelve el puerto preferido si está libre; si no, uno libre que elija Windows.

    Así el tablero abre aunque otro programa (u otro tablero) ya use el 8501.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as prueba:
        try:
            prueba.bind(("127.0.0.1", preferido))
            return preferido
        except OSError:
            prueba.bind(("127.0.0.1", 0))
            return prueba.getsockname()[1]


def tablero_responde(url):
    """True si el tablero ya contesta en /_stcore/health (Streamlit terminó de arrancar)."""
    try:
        with urllib.request.urlopen(f"{url}/_stcore/health", timeout=2) as respuesta:
            return respuesta.status == 200
    except OSError:  # todavía no escucha (o no contestó a tiempo)
        return False


def anunciar_tablero_listo(url):
    """Avisa que el tablero ya responde y abre el navegador (salvo con INVERSIONES_SIN_NAVEGADOR)."""
    print(f"\n✅ Tablero listo en {url}")
    if not os.getenv("INVERSIONES_SIN_NAVEGADOR"):
        webbrowser.open(url)
    print("   Para cerrarlo, cierra esta ventana.")


def abrir_navegador_cuando_responda(url):
    """Espera a que el tablero responda y entonces abre el navegador.

    Corre en segundo plano mientras Streamlit arranca. Pregunta cada segundo a
    /_stcore/health, que responde "ok" cuando el tablero ya está listo.
    """
    inicio = time.time()
    while time.time() - inicio < ESPERA_MAXIMA_S:
        if tablero_responde(url):
            anunciar_tablero_listo(url)
            return
        time.sleep(1)
    print(f"\n⚠️ El tablero tardó más de lo normal. Ábrelo a mano en el navegador: {url}")


def arrancar_streamlit(puerto):
    """Corre el tablero de Streamlit en este proceso, en el puerto dado (no regresa hasta cerrarlo)."""
    from streamlit.web import bootstrap  # se importa aquí: tarda unos segundos en cargar

    if not APP_TABLERO.exists():
        print(f"No se encontró el tablero en {APP_TABLERO}.")
        return 1
    opciones = {**OPCIONES_STREAMLIT, "server.port": puerto}
    bootstrap.load_config_options(flag_options=opciones)
    bootstrap.run(str(APP_TABLERO), False, [], opciones)
    return 0


def abrir_tablero():
    """Modo de texto: arranca el tablero aquí y abre el navegador cuando esté listo.

    Se queda corriendo hasta que se cierra la ventana.
    """
    puerto = puerto_libre(PUERTO_PREFERIDO)
    url = f"http://localhost:{puerto}"
    print(f"Abriendo el tablero en {url} ... (tarda unos segundos)")
    threading.Thread(target=abrir_navegador_cuando_responda, args=(url,), daemon=True).start()
    return arrancar_streamlit(puerto)


def correr_tablero_aqui(puerto):
    """Modo "--tablero 8501": el tablero en su propio proceso (lo arranca la ventana de carga)."""
    sys.stderr.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    return arrancar_streamlit(int(puerto))


def copiar_salida(proceso, prefijo="    "):
    """Imprime lo que escribe un proceso (el tablero), renglón por renglón, mientras corra."""
    for renglon in io.TextIOWrapper(proceso.stdout, encoding="utf-8", errors="replace"):
        print(prefijo + renglon.rstrip("\r\n"))


def abrir_tablero_aparte():
    """Modo ventana: arranca el tablero en su propio proceso y espera a que responda.

    Devuelve True si quedó listo (o si tarda pero sigue arrancando) y False si no arrancó.
    """
    if not APP_TABLERO.exists():
        senal("fin_paso", numero=5, resultado="error")
        error(f"No se encontró el tablero en {APP_TABLERO}.")
        return False
    puerto = puerto_libre(PUERTO_PREFERIDO)
    url = f"http://localhost:{puerto}"
    print(f"Abriendo el tablero en {url} ... (tarda unos segundos)")
    proceso = subprocess.Popen(comando_propio("--tablero", str(puerto)), cwd=CARPETA_PROYECTO,
                               env=dict(os.environ, PYTHONIOENCODING="utf-8"),
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, creationflags=SIN_VENTANA_NUEVA)
    PROCESOS.add(proceso)
    threading.Thread(target=copiar_salida, args=(proceso,), daemon=True).start()
    inicio = time.time()
    while time.time() - inicio < ESPERA_MAXIMA_S:
        if proceso.poll() is not None:  # el tablero se cerró solo: algo falló al arrancar
            senal("fin_paso", numero=5, resultado="error")
            error("El tablero no pudo arrancar. Vuelve a abrir el programa; si sigue pasando, "
                  "revisa «Ver detalles».")
            return False
        if tablero_responde(url):
            anunciar_tablero_listo(url)
            senal("fin_paso", numero=5, resultado="listo")
            senal("tablero_listo", url=url)
            return True
        time.sleep(1)
    senal("fin_paso", numero=5, resultado="aviso", detalle="tardó más de lo normal")
    aviso(f"El tablero tardó más de lo normal. Si no se abre, presiona «Abrir tablero» en un "
          f"momento o ábrelo a mano en el navegador: {url}")
    senal("tablero_listo", url=url)
    return True


def detener_todo():
    """Cierra las etapas y el tablero que sigan corriendo (al cerrar la ventana de carga)."""
    for proceso in list(PROCESOS):
        if proceso.poll() is None:
            if sys.platform == "win32":  # /T: también los procesos que abrió (Streamlit, etc.)
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proceso.pid)],
                               capture_output=True, creationflags=SIN_VENTANA_NUEVA)
            else:
                proceso.kill()
        PROCESOS.discard(proceso)


def abrir_consola_propia():
    """Abre una ventana negra para el modo de texto.

    El .exe se construye sin ventana negra (27/11/2026). Si se abre con doble clic y la
    ventana de carga no se puede usar, no habría dónde mostrar el avance: se abre una.
    """
    if sys.platform != "win32":
        return
    try:
        if ctypes.windll.kernel32.AllocConsole():
            sys.stdout = open("CONOUT$", "w", encoding="utf-8", buffering=1)
            sys.stderr = sys.stdout
            sys.stdin = open("CONIN$", "r", encoding="utf-8")
    except (AttributeError, OSError):
        pass


# ----------------------------------------------------------------------
# Programa principal
# ----------------------------------------------------------------------
def encabezado():
    """Las primeras líneas de la bitácora."""
    print(LINEA)
    print("INVERSIONES CON MAYOR GANANCIA Y MENOR RIESGO (DESDE 2001)")
    print(f"Inicio: {datetime.now():%d/%m/%Y %H:%M}")
    print(LINEA)


def trabajo_con_ventana():
    """Modo ventana: los 5 pasos. Corre en un hilo aparte mientras la ventana se dibuja."""
    inicio = time.time()
    try:
        encabezado()
        cargar_secretos()
        evitar_suspension(True)  # vale para este hilo, que es el que trabaja
        listo = preparar_datos()
        print(f"\nTiempo total: {duracion(time.time() - inicio)}")
        if listo:
            paso(5, "Abrir el tablero", tiempo_corto="unos segundos")
            listo = abrir_tablero_aparte()
    except Exception:  # un error del propio lanzador: queda en la bitácora y en la ventana
        traceback.print_exc(file=sys.stdout)
        error(f"Error inesperado. El detalle quedó en {BITACORA}.")
        listo = False
    finally:
        evitar_suspension(False)
    if not listo:
        senal("fin", exito=False)


def main_ventana():
    """Modo ventana (desde el 27/11/2026). Devuelve el código de salida, o None si la ventana
    no se pudo abrir (entonces se usa el modo de texto)."""
    global INTERFAZ
    try:
        from ventana_carga.ventana import VentanaCarga  # trae tkinter: solo en este modo
        ventana = VentanaCarga(al_cerrar=detener_todo,
                               sin_pausa=bool(os.getenv("INVERSIONES_SIN_PAUSA")))
    except Exception as problema:  # sin tkinter o sin pantalla
        print(f"No se pudo abrir la ventana de carga ({type(problema).__name__}: {problema}); "
              "se usa el modo de texto.")
        return None
    INTERFAZ = ventana
    consola, archivo = iniciar_bitacora(oyente=ventana.escribir)
    codigo = ventana.correr(trabajo_con_ventana)  # se queda aquí hasta que se cierra la ventana
    detener_todo()
    INTERFAZ = None
    try:
        terminar_bitacora(consola, archivo)
    except (OSError, ValueError):
        pass
    return codigo


def main_consola():
    """Modo de texto (como hasta el 27/11/2026): la ventana negra con el avance."""
    poner_titulo_ventana()
    consola, archivo = iniciar_bitacora()
    inicio = time.time()
    try:
        encabezado()
        cargar_secretos()
        evitar_suspension(True)
        listo = preparar_datos()
        print(f"\nTiempo total: {duracion(time.time() - inicio)}")
        if listo:
            paso(5, "Abrir el tablero")
    except KeyboardInterrupt:
        print("\nSe canceló (Ctrl+C).")
        listo = False
    except Exception:  # un error del propio lanzador: queda en la bitácora y la ventana no se cierra
        traceback.print_exc(file=sys.stdout)
        print(f"\n❌ Error inesperado. El detalle quedó en {BITACORA}.")
        listo = False
    finally:
        evitar_suspension(False)
        terminar_bitacora(consola, archivo)
    if not listo:
        esperar_enter()
        return 1
    return abrir_tablero()


def main():
    """Prepara los datos (pasos 1 a 4) y abre el tablero (paso 5)."""
    # Dentro del .exe sin ventana negra, abierto con doble clic, no hay salida: lo que se
    # imprime se tira (la ventana de carga y la bitácora lo reciben por su lado).
    sin_salida = sys.stdout is None
    if sin_salida:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = sys.stdout
    # utf-8: acentos y emojis en la ventana negra. line_buffering: cada renglón se escribe al
    # momento aunque la salida vaya a un archivo (si no, el aviso "Tablero listo" se quedaba
    # en memoria y las pruebas no lo veían).
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    if len(sys.argv) >= 3 and sys.argv[1] == "--etapa":
        return correr_etapa_aqui(sys.argv[2])
    if len(sys.argv) >= 3 and sys.argv[1] == "--tablero":
        return correr_tablero_aqui(sys.argv[2])

    if not os.getenv("INVERSIONES_SIN_VENTANA"):
        codigo = main_ventana()
        if codigo is not None:
            sys.stdout.flush()
            os._exit(codigo)  # sin esperar al hilo de trabajo, si se cerró a la mitad
    if sin_salida:
        abrir_consola_propia()
    return main_consola()


if __name__ == "__main__":
    sys.exit(main())
