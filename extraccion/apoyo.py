"""
Herramientas comunes de la extracción.

Aquí está lo que comparten todas las fuentes: la configuración general, las
peticiones a internet con pausa, la revisión de robots.txt, el guardado de los
CSV, el respaldo cuando una fuente falla, el resumen final y el registro de
descargas (data/registro_descargas.json).

Registro de descargas (desde el 25/11/2026, fase 3 del ejecutable):
  - Por cada fuente guarda cuándo se revisó, qué pasó ("nuevo", "sin cambios",
    "respaldo" o "sin datos"), cuántas filas tiene, hasta qué fecha llegan sus
    datos y la huella md5 de su CSV.
  - "hubo_cambios" dice si cambió la huella de algún archivo de data/crudo/.
    El lanzador lo usa para saber si hace falta volver a limpiar y analizar.
"""
import hashlib
import json
import random
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import pandas as pd
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding="utf-8")  # evita caracteres raros en la consola

# ----------------------------------------------------------------------
# Configuración general
# ----------------------------------------------------------------------
# Las rutas parten de la ubicación del programa, no de la carpeta desde donde
# se ejecuta el comando, para que los CSV siempre queden en el mismo lugar.
if getattr(sys, "frozen", False):
    # Empaquetado como .exe: __file__ apunta a una carpeta temporal, así que
    # se usa la carpeta donde está el .exe.
    CARPETA_PROYECTO = Path(sys.executable).resolve().parent
else:
    # Como script: extraccion/apoyo.py -> carpeta del proyecto.
    CARPETA_PROYECTO = Path(__file__).resolve().parent.parent
CARPETA_CRUDO = CARPETA_PROYECTO / "data" / "crudo"
# Subcarpeta de cada archivo crudo, con los mismos grupos que fuentes/:
# apoyo (para convertir y comparar), seguras y generales (inversiones).
# Un archivo nuevo se agrega aquí y el resto del programa lo encuentra solo.
GRUPOS_CRUDO = {
    "apoyo": ["banxico_apoyo", "bce_divisas", "wikipedia_empresas"],
    "seguras": ["banxico_cetes", "damodaran_bonos_usa", "fred_tasas_seguras"],
    "generales": ["damodaran_riesgo", "fred_bonos_empresas", "oecd_acciones",
                  "yahoo_precios_mensuales", "yahoo_fallidos", "yahoo_bitcoin",
                  "yahoo_indices"],
}
CARPETA_DE = {nombre: grupo for grupo, nombres in GRUPOS_CRUDO.items() for nombre in nombres}
load_dotenv(CARPETA_PROYECTO / ".env")  # lee el archivo .env

# Nombre con el que se presenta el programa ante los sitios (User-Agent)
AGENTE = "ProyectoETL-TecNM/1.0 (proyecto escolar)"
HEADERS = {"User-Agent": AGENTE}
TIEMPO_MAXIMO = 60  # segundos que se espera la respuesta de un sitio
# Segundos para lograr la conexión (25/11/2026). Si un sitio no contesta ni
# siquiera para conectarse, se pasa a su respaldo sin esperar el minuto completo.
TIEMPO_CONEXION = 15

# Periodo de las series: se descarga desde 2000 hasta hoy. El rendimiento de
# 2001 necesita los datos de cierre de 2000 (dólar, inflación, bolsa).
# La limpieza solo analiza los años completos (24/11/2026): el
# 25/11/2026 se descarga hasta esa fecha y se analiza de 2001 a 2025.
HOY = date.today()
FECHA_INICIO = "2000-01-01"
FECHA_FIN = HOY.isoformat()
# Meses para Yahoo (fechas del día 1, como las da Yahoo en datos mensuales).
# El mes en curso no se guarda porque su precio cambia cada día.
INICIO_MES_ACTUAL = HOY.replace(day=1).isoformat()                     # 2026-11-01
ULTIMO_MES_COMPLETO = (HOY.replace(day=1) - timedelta(days=1)).replace(day=1).isoformat()  # 2026-10-01

# Registro de descargas: qué se bajó, cuándo y hasta qué fecha llegan los datos.
ARCHIVO_REGISTRO = CARPETA_PROYECTO / "data" / "registro_descargas.json"

# Página de internet de cada fuente (25/11/2026, fase 7): si una falla, el aviso dice cuál
# página no respondió y qué datos trae. Se guarda en el registro y la usa el lanzador.
# Nombre del CSV -> (página, dirección, qué trae).
PAGINAS = {
    "banxico_cetes": ("Banxico", "www.banxico.org.mx", "las tasas de CETES"),
    "banxico_apoyo": ("Banxico", "www.banxico.org.mx", "el dólar y la inflación"),
    "bce_divisas": ("Banco Central Europeo", "data-api.ecb.europa.eu",
                    "el euro contra el peso, la libra y el yen"),
    "oecd_acciones": ("OCDE", "sdmx.oecd.org", "las bolsas de 6 países"),
    # Desde el 26/11/2026 Damodaran solo sirve para comprobar (ver SOLO_PARA_COMPROBAR).
    "damodaran_bonos_usa": ("Damodaran, Universidad de Nueva York", "pages.stern.nyu.edu",
                            "los datos anuales con los que se comprueban los bonos del "
                            "gobierno de EE. UU."),
    "damodaran_riesgo": ("Damodaran, Universidad de Nueva York", "pages.stern.nyu.edu",
                         "los datos anuales con los que se comprueban el S&P 500, el oro y "
                         "los bonos de empresas"),
    # FRED, desde el 26/11/2026 (análisis mensual).
    "fred_tasas_seguras": ("FRED, Reserva Federal de St. Louis", "fred.stlouisfed.org",
                           "las tasas de los bonos del gobierno de EE. UU."),
    "fred_bonos_empresas": ("FRED, Reserva Federal de St. Louis", "fred.stlouisfed.org",
                            "la tasa de los bonos de empresas de EE. UU."),
    "wikipedia_empresas": ("Wikipedia", "en.wikipedia.org", "las empresas de cada índice"),
    "yahoo_precios_mensuales": ("Yahoo Finance", "finance.yahoo.com",
                                "los precios de las empresas"),
    "yahoo_bitcoin": ("Yahoo Finance", "finance.yahoo.com", "el precio del bitcoin"),
    "yahoo_indices": ("Yahoo Finance", "finance.yahoo.com",
                      "el S&P 500 con dividendos y el oro"),
}


# Fuentes que solo sirven para comprobar (26/11/2026, análisis mensual):
# si no responden y no hay datos guardados, la extracción NO termina con
# error; la limpieza sigue sin la comparación con Damodaran y lo avisa.
SOLO_PARA_COMPROBAR = {"damodaran_bonos_usa", "damodaran_riesgo"}


def pagina_de(nombre):
    """"Página (dirección)" de una fuente, para los mensajes: "Banxico (www.banxico.org.mx)"."""
    pagina, direccion, _ = PAGINAS.get(nombre, (nombre, "", ""))
    return f"{pagina} ({direccion})" if direccion else pagina

# Lo que pasó con cada fuente, para el resumen final: (fuente, estado, filas)
resumen = []
# Lo que pasó con cada fuente en esta ejecución, para el registro (nombre -> datos).
registro_fuentes = {}
# Datos extra que una fuente quiere guardar en el registro (Yahoo: qué meses revisó).
extras = {}
# Advertencias sobre los datos descargados, para mostrarlas al final.
avisos = []
# Indica si ya se hizo alguna petición, para saber cuándo hay que pausar.
hubo_peticion = False


class FuenteNoDisponible(Exception):
    """Problema ya explicado en español; se muestra tal cual al usuario."""


# ----------------------------------------------------------------------
# Peticiones a internet
# ----------------------------------------------------------------------
def pausa():
    """Espera de 2 a 4 segundos entre peticiones para no saturar los sitios."""
    time.sleep(random.uniform(2, 4))


def pedir(metodo, url, encabezados=None, **opciones):
    """Hace una petición HTTP, siempre con pausa previa e identificándose.

    Es el único punto del programa que se conecta a internet, así la pausa y
    el User-Agent se aplican a todas las peticiones sin excepción.
    Devuelve la respuesta sin revisar su código de estado.
    """
    global hubo_peticion
    if hubo_peticion:
        pausa()
    hubo_peticion = True
    return requests.request(metodo, url, timeout=(TIEMPO_CONEXION, TIEMPO_MAXIMO),
                            headers={**HEADERS, **(encabezados or {})},
                            **opciones)


def descargar(metodo, url, **opciones):
    """Hace una petición y lanza un error si el sitio respondió con un fallo."""
    respuesta = pedir(metodo, url, **opciones)
    respuesta.raise_for_status()
    return respuesta


def revisar_robots(url):
    """Detiene la descarga si el robots.txt del sitio no permite la página.

    Si el sitio no tiene robots.txt (error 4xx) no hay restricciones. Si no se
    pudo leer por otra causa, no se puede saber si está permitido y la página
    no se descarga.
    """
    partes = urlparse(url)
    url_robots = f"{partes.scheme}://{partes.netloc}/robots.txt"
    respuesta = pedir("GET", url_robots)
    if 400 <= respuesta.status_code < 500:
        return
    respuesta.raise_for_status()
    reglas = RobotFileParser()
    reglas.parse(respuesta.text.splitlines())
    if not reglas.can_fetch(AGENTE, url):
        raise FuenteNoDisponible(
            "El robots.txt del sitio no permite descargar esta página. Se omite.")


def filas_propias(tabla):
    """Devuelve las filas de una tabla sin incluir las de tablas anidadas."""
    return [fila for fila in tabla.find_all("tr")
            if fila.find_parent("table") is tabla]


def leer_tabla_html(html, texto_en_tabla):
    """Devuelve, como texto y sin cambios, la tabla que contenga cierto texto.

    BeautifulSoup analiza el HTML descargado con requests, busca las tablas
    que contienen el texto indicado y elige la de más filas. Las celdas que
    abarcan varias columnas o filas (colspan y rowspan) se repiten en cada
    posición que ocupan, para que todas las filas tengan el mismo tamaño.
    """
    sopa = BeautifulSoup(html, "lxml")
    # El texto se compara con espacios normalizados, porque un título puede
    # venir partido en dos renglones dentro del HTML.
    candidatas = [t for t in sopa.find_all("table")
                  if texto_en_tabla in " ".join(t.get_text(" ").split())]
    if not candidatas:
        raise FuenteNoDisponible(
            f"No se encontró en la página una tabla con '{texto_en_tabla}'.")
    tabla = max(candidatas, key=lambda t: len(filas_propias(t)))

    filas = []
    pendientes = {}  # columna -> (texto, filas que aún ocupa) por rowspan
    for fila_html in filas_propias(tabla):
        fila = []
        celdas = iter(fila_html.find_all(["td", "th"], recursive=False))
        columna = 0
        while True:
            if columna in pendientes:  # celda que viene de una fila anterior
                texto, restantes = pendientes[columna]
                fila.append(texto)
                if restantes == 1:
                    del pendientes[columna]
                else:
                    pendientes[columna] = (texto, restantes - 1)
                columna += 1
                continue
            celda = next(celdas, None)
            if celda is None:
                break
            texto = " ".join(celda.get_text(" ").split())
            ancho = int(celda.get("colspan", 1) or 1)
            alto = int(celda.get("rowspan", 1) or 1)
            for _ in range(ancho):
                fila.append(texto)
                if alto > 1:
                    pendientes[columna] = (texto, alto - 1)
                columna += 1
        if any(fila):  # se omiten las filas sin ningún texto
            filas.append(fila)

    ancho_tabla = max(len(f) for f in filas)
    filas = [f + [""] * (ancho_tabla - len(f)) for f in filas]
    return pd.DataFrame(filas)


# ----------------------------------------------------------------------
# Guardado, respaldo y manejo de errores
# ----------------------------------------------------------------------
def ruta_crudo(nombre):
    """Ruta de data/crudo/<grupo>/<nombre>.csv según GRUPOS_CRUDO."""
    if nombre not in CARPETA_DE:
        raise ValueError(f"'{nombre}' no está en GRUPOS_CRUDO (extraccion/apoyo.py).")
    return CARPETA_CRUDO / CARPETA_DE[nombre] / f"{nombre}.csv"


def guardar(df, nombre):
    """Guarda el DataFrame crudo en data/crudo/<grupo>/<nombre>.csv con acentos para Excel."""
    ruta = ruta_crudo(nombre)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(ruta, index=False, encoding="utf-8-sig")
    print(f"   Guardado en: {ruta.relative_to(CARPETA_PROYECTO)}")


def usar_respaldo(nombre):
    """Carga el último CSV guardado de la fuente. Devuelve None si no existe."""
    ruta = ruta_crudo(nombre)
    if not ruta.exists():
        print("   No hay datos guardados de esta fuente todavía.")
        resumen.append((nombre, "SIN DATOS", 0))
        return None
    df = pd.read_csv(ruta, dtype=str, keep_default_na=False,
                     encoding="utf-8-sig")
    print(f"   Se usaron los datos guardados anteriormente ({len(df)} filas).")
    resumen.append((nombre, "datos guardados anteriormente", len(df)))
    return df


def explicar_error(error):
    """Traduce un error técnico a una frase sencilla en español."""
    if isinstance(error, FuenteNoDisponible):
        return str(error)
    if isinstance(error, requests.Timeout):
        return "El sitio tardó demasiado en responder."
    if isinstance(error, requests.ConnectionError):
        return "No se pudo conectar. Revisa tu conexión a internet."
    if isinstance(error, requests.HTTPError):
        codigo = error.response.status_code
        if codigo in (401, 403):
            return f"El sitio rechazó el acceso (código {codigo})."
        if codigo == 429:
            return "El sitio pidió esperar por exceso de consultas (código 429)."
        return f"El sitio respondió con un error (código {codigo})."
    if isinstance(error, PermissionError):
        return "No se pudo escribir el CSV. Ciérralo si está abierto en Excel."
    return f"Los datos no llegaron como se esperaba ({error!r})."


def procesar_fuente(nombre, descripcion, obtener_datos):
    """Ejecuta una descarga completa sin dejar que un fallo detenga el programa.

    obtener_datos es una función sin parámetros que devuelve un DataFrame.
    Si todo sale bien, guarda el CSV; si algo falla, usa el último guardado.
    En los dos casos anota en el registro qué pasó, comparando la huella md5
    del CSV antes y después.
    """
    print(f"\n-> Descargando {descripcion}...")
    ruta = ruta_crudo(nombre)
    huella_antes = huella(ruta)
    try:
        df = obtener_datos()
        if df.empty:
            raise FuenteNoDisponible("La fuente respondió, pero sin datos.")
        guardar(df, nombre)
    except Exception as error:
        problema = explicar_error(error)
        print(f"   Problema: {problema}")
        extras.pop(nombre, None)  # lo que anotó una descarga que falló no sirve
        df = usar_respaldo(nombre)
        anotar_en_registro(nombre, descripcion, "sin datos" if df is None else "respaldo", df,
                           problema)
        return df
    resultado = "sin cambios" if huella(ruta) == huella_antes else "nuevo"
    resumen.append((nombre, "descarga nueva" if resultado == "nuevo"
                    else "revisada, sin cambios", len(df)))
    anotar_en_registro(nombre, descripcion, resultado, df)
    return df


# ----------------------------------------------------------------------
# Registro de descargas (data/registro_descargas.json)
# ----------------------------------------------------------------------
def huella(ruta):
    """Huella md5 del contenido de un CSV, sin importar el orden de sus renglones.

    Devuelve None si no existe. Cambia si cambia un solo dato, pero no si solo
    cambia el orden: Banxico entrega sus 4 series de CETES en distinto orden
    en cada consulta (visto el 25/11/2026), con los mismos datos. Los renglones
    se ordenan solo para calcular la huella; el archivo queda como llegó.
    """
    ruta = Path(ruta)
    if not ruta.exists():
        return None
    renglones = sorted(ruta.read_bytes().splitlines())
    return hashlib.md5(b"\n".join(renglones)).hexdigest()


def huellas_crudo():
    """Huella md5 de cada CSV de data/crudo/ (ruta relativa -> md5)."""
    return {ruta.relative_to(CARPETA_CRUDO).as_posix(): huella(ruta)
            for ruta in sorted(CARPETA_CRUDO.rglob("*.csv"))}


def leer_registro():
    """Lee el registro de la ejecución anterior. Devuelve {} si no existe o está dañado."""
    try:
        return json.loads(ARCHIVO_REGISTRO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# Se lee una sola vez, al empezar: es el registro de la ejecución ANTERIOR.
REGISTRO_ANTERIOR = leer_registro()


def registro_anterior(nombre):
    """Lo que el registro anterior guardó de una fuente ({} si nunca se registró)."""
    return REGISTRO_ANTERIOR.get("fuentes", {}).get(nombre, {})


def anotar(nombre, **datos):
    """Guarda datos extra de una fuente para el registro (los usa Yahoo)."""
    extras.setdefault(nombre, {}).update(datos)


def datos_hasta(nombre, df):
    """Fecha del dato más reciente de una fuente, como texto (o None si no tiene fechas).

    Cada fuente guarda la fecha a su manera: Banxico dd/mm/aaaa, BCE, FRED y
    Yahoo aaaa-mm-dd, la OCDE aaaa-mm y Damodaran solo el año en la primera columna.
    """
    if df is None or df.empty:
        return None
    if "fecha" in df.columns:
        fechas = df["fecha"].astype(str)
        formato = "%d/%m/%Y" if fechas.str.match(r"\d{2}/\d{2}/\d{4}").all() else "%Y-%m-%d"
        maxima = pd.to_datetime(fechas, format=formato, errors="coerce").max()
        return None if pd.isna(maxima) else maxima.date().isoformat()
    if "TIME_PERIOD" in df.columns:
        return str(df["TIME_PERIOD"].max())
    if nombre.startswith("damodaran"):
        primera = df[df.columns[0]].astype(str)
        anios = primera[primera.str.fullmatch(r"\d{4}")]
        return anios.max() if len(anios) else None
    return None


def anotar_en_registro(nombre, descripcion, resultado, df, problema=None):
    """Anota en registro_fuentes lo que pasó con una fuente en esta ejecución.

    resultado: "nuevo" (cambió su CSV), "sin cambios", "respaldo" (falló y se
    usó el CSV anterior) o "sin datos" (falló y no había CSV).
    problema: por qué falló, en español (explicar_error); None si salió bien.
    pagina, direccion y contenido salen de PAGINAS: con ellos el lanzador dice
    qué página no respondió.
    """
    ahora = datetime.now().isoformat(timespec="seconds")
    anterior = registro_anterior(nombre)
    salio_bien = resultado in ("nuevo", "sin cambios")
    pagina, direccion, contenido = PAGINAS.get(nombre, (nombre, "", ""))
    registro_fuentes[nombre] = {
        # Con un respaldo se conservan los datos extra de la vez anterior,
        # porque describen el CSV que se está usando.
        **anterior,
        "descripcion": descripcion,
        "pagina": pagina,
        "direccion": direccion,
        "contenido": contenido,
        "problema": problema,
        "revisado": ahora,
        "resultado": resultado,
        "ultima_revision_buena": ahora if salio_bien else anterior.get("ultima_revision_buena"),
        "filas": 0 if df is None else len(df),
        "datos_hasta": datos_hasta(nombre, df),
        "md5": huella(ruta_crudo(nombre)),
        # Qué partes usaron sus datos guardados en ESTA ejecución (Wikipedia por índice,
        # Yahoo si limitó las consultas). Se reinicia cada vez; lo llena anotar().
        "respaldo_parcial": [],
        **(extras.pop(nombre, {}) if salio_bien else {}),
    }


def guardar_registro(huellas_antes):
    """Escribe data/registro_descargas.json al terminar la extracción y lo devuelve.

    huellas_antes son las huellas de data/crudo/ tomadas al empezar: si alguna
    cambió, "hubo_cambios" es True y hay que volver a limpiar y analizar.
    "fuentes_incompletas" (30/11/2026): las que se quedaron con partes sin ningún dato,
    ni nuevo ni guardado (Yahoo, si se cortó la primera vez); extraccion/main.py
    termina entonces con 1.
    """
    huellas_despues = huellas_crudo()
    cambiados = sorted(archivo for archivo in set(huellas_antes) | set(huellas_despues)
                       if huellas_antes.get(archivo) != huellas_despues.get(archivo))
    registro = {
        "ultima_extraccion": datetime.now().isoformat(timespec="seconds"),
        "periodo_descarga": {"desde": FECHA_INICIO, "hasta": FECHA_FIN},
        "ultimo_mes_completo": ULTIMO_MES_COMPLETO,
        "hubo_cambios": bool(cambiados),
        "archivos_cambiados": cambiados,
        # Completas ("respaldo") o en parte ("respaldo_parcial", por ejemplo un índice de Wikipedia).
        "fuentes_con_respaldo": sorted(n for n, d in registro_fuentes.items()
                                       if d["resultado"] == "respaldo" or d.get("respaldo_parcial")),
        "fuentes_sin_datos": sorted(n for n, d in registro_fuentes.items()
                                    if d["resultado"] == "sin datos"),
        "fuentes_incompletas": sorted(n for n, d in registro_fuentes.items()
                                      if d.get("empresas_sin_datos")),
        "huellas_crudo": huellas_despues,
        # Las fuentes que no se corrieron esta vez conservan su registro anterior.
        "fuentes": {**REGISTRO_ANTERIOR.get("fuentes", {}), **registro_fuentes},
    }
    ARCHIVO_REGISTRO.parent.mkdir(parents=True, exist_ok=True)
    temporal = ARCHIVO_REGISTRO.with_suffix(".tmp")
    temporal.write_text(json.dumps(registro, ensure_ascii=False, indent=1), encoding="utf-8")
    temporal.replace(ARCHIVO_REGISTRO)  # si algo falla a medias, el registro viejo queda intacto
    print(f"\nRegistro de descargas: {ARCHIVO_REGISTRO.relative_to(CARPETA_PROYECTO)}")
    return registro


def mostrar_resumen():
    """Imprime qué pasó con cada fuente al terminar."""
    print("\n" + "=" * 62)
    print("RESUMEN DE LA EXTRACCIÓN")
    print("=" * 62)
    for fuente, estado, filas in resumen:
        print(f"  {fuente:<24} {estado:<30} {filas:>7} filas")
    for texto in avisos:
        print(f"\n  ⚠️  {texto}")
    print(f"\nLos archivos están en: {CARPETA_CRUDO}")


def avisar(texto):
    """Guarda una advertencia sobre los datos para mostrarla en el resumen final.

    No cambia ningún dato: solo informa. Las correcciones se hacen en la limpieza.
    """
    print(f"   AVISO: {texto}")
    avisos.append(texto)
