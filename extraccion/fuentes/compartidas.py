"""
Descargas compartidas por fuentes de distintas carpetas.

Damodaran publica en una sola tabla los bonos seguros de EE.UU. y las
inversiones con riesgo, y la API de Banxico entrega con la misma consulta los
CETES y los datos de apoyo. FRED (desde el 26/11/2026, para el análisis
mensual) da en la misma dirección las tasas de los bonos del gobierno (seguras)
y la de los bonos de empresas (generales). El código común está aquí para no
repetirlo.
"""
import io
import os

import pandas as pd

from apoyo import (FECHA_FIN, FECHA_INICIO, FuenteNoDisponible, descargar,
                   leer_tabla_html, pedir, revisar_robots)

# ----------------------------------------------------------------------
# Damodaran, NYU Stern (scraping)
# ----------------------------------------------------------------------
URL_DAMODARAN = ("https://pages.stern.nyu.edu/~adamodar/New_Home_Page/"
                 "datafile/histretSP.html")
# Títulos que deben aparecer en la tabla. Si faltan, la página cambió.
COLUMNAS_DAMODARAN = [
    "Year", "S&P 500 (includes dividends)", "US Small cap (bottom decile)",
    "3-month T.Bill", "US T. Bond (10-year)", "Baa Corporate Bond",
    "Real Estate", "Gold",
]
# Resultado de la descarga, para no pedir la página dos veces por ejecución.
_resultado_damodaran = {}


def _descargar_damodaran():
    """Descarga la tabla completa y comprueba que traiga las columnas esperadas."""
    revisar_robots(URL_DAMODARAN)
    df = leer_tabla_html(descargar("GET", URL_DAMODARAN).text, "S&P 500")
    titulos = " ".join(" ".join(df.iloc[:2].to_numpy().ravel()).split())
    faltantes = [c for c in COLUMNAS_DAMODARAN if c not in titulos]
    if faltantes:
        raise FuenteNoDisponible(f"Faltan columnas en la tabla: {faltantes}")
    return df


def tabla_damodaran():
    """Devuelve la tabla de Damodaran, descargándola solo la primera vez.

    También se recuerda un error, para que la segunda fuente no vuelva a
    intentar la descarga y ambas usen su respaldo.
    """
    if "tabla" not in _resultado_damodaran:
        try:
            _resultado_damodaran["tabla"] = _descargar_damodaran()
        except Exception as error:
            _resultado_damodaran["tabla"] = error
    resultado = _resultado_damodaran["tabla"]
    if isinstance(resultado, Exception):
        raise resultado
    return resultado


def columnas_damodaran(df, palabras):
    """Devuelve la columna del año y las de las inversiones indicadas.

    Cada inversión aparece dos veces en la tabla: su rendimiento anual y su
    valor acumulado de $100. Se identifican por el título de la segunda fila.
    Los valores no se modifican, solo se eligen columnas.
    """
    titulos = df.iloc[1]
    elegidas = [0]
    for palabra in palabras:
        columnas = [j for j in df.columns[1:] if palabra in titulos[j]]
        if len(columnas) != 2:
            raise FuenteNoDisponible(
                f"La columna '{palabra}' no aparece como se esperaba.")
        elegidas += columnas
    elegidas.sort()
    return df[elegidas].set_axis(range(len(elegidas)), axis=1)


def mostrar_anios(df):
    """Imprime cuántos años trae la tabla y su rango."""
    anios = df[0][df[0].str.fullmatch(r"\d{4}")]
    print(f"   Se obtuvieron {len(anios)} años "
          f"(de {anios.iloc[0]} a {anios.iloc[-1]}).")


# ----------------------------------------------------------------------
# Banxico SIE (API)
# ----------------------------------------------------------------------
URL_BANXICO_API = "https://www.banxico.org.mx/SieAPIRest/service/v1/series"
TOKEN_BANXICO = os.getenv("BANXICO_TOKEN")


def consultar_banxico(series):
    """Consulta series de Banxico SIE y devuelve una fila por dato.

    series es un diccionario clave -> nombre de la serie en el CSV.
    """
    if not TOKEN_BANXICO:
        raise FuenteNoDisponible("Falta BANXICO_TOKEN en el archivo .env.")
    claves = ",".join(series)
    url = f"{URL_BANXICO_API}/{claves}/datos/{FECHA_INICIO}/{FECHA_FIN}"
    respuesta = pedir("GET", url, encabezados={"Bmx-Token": TOKEN_BANXICO})
    # Banxico avisa de un token incorrecto con un código 400 genérico.
    if "Token inválido" in respuesta.text:
        raise FuenteNoDisponible(
            "Banxico rechazó el token. Revisa BANXICO_TOKEN en el archivo .env.")
    respuesta.raise_for_status()
    filas = []
    for serie in respuesta.json()["bmx"]["series"]:
        nombre = series.get(serie["idSerie"], serie["idSerie"])
        for punto in serie.get("datos", []):
            filas.append({"serie": nombre,
                          "fecha": punto["fecha"],
                          "valor": punto["dato"]})
    df = pd.DataFrame(filas, columns=["serie", "fecha", "valor"])
    for nombre in series.values():
        cantidad = (df["serie"] == nombre).sum()
        aviso = "  <- AVISO: llegó vacía" if cantidad == 0 else ""
        print(f"   {nombre}: {cantidad} registros{aviso}")
    return df


# ----------------------------------------------------------------------
# FRED, Reserva Federal de St. Louis (CSV público, sin token)
# ----------------------------------------------------------------------
# Desde el 26/11/2026 (fase M1 del análisis mensual): las tasas mensuales con
# las que se estima el rendimiento de cada mes del T-Bill, del bono del Tesoro
# a 10 años y de los bonos de empresas (Damodaran solo los tiene por año).
# Cada serie se pide con ?id=<SERIE> y llega con dos columnas:
# observation_date (aaaa-mm-01) y la serie (tasa anual en %, por ejemplo 4.14).
# Cita: "FRED, Federal Reserve Bank of St. Louis"; la serie BAA es © Moody's.
URL_FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv"
# Resultado de la revisión del robots.txt, para hacerla una sola vez por ejecución.
_resultado_fred = {}


def _revisar_robots_fred():
    """Revisa una sola vez por ejecución que el robots.txt de FRED permita sus CSV.

    Todas las series están en la misma dirección (/graph/fredgraph.csv; solo
    cambia el ?id=) y las reglas del robots.txt son por dirección, así que
    basta revisarla una vez. El 26/11/2026 la permite y pide "Crawl-delay: 1"
    (un segundo entre peticiones): la pausa de 2 a 4 segundos de pedir() ya lo
    cumple.
    También se recuerda un error, para que el segundo archivo de FRED no vuelva
    a esperar la conexión y use su respaldo, igual que con Damodaran.
    """
    if "robots" not in _resultado_fred:
        try:
            revisar_robots(URL_FRED)
            _resultado_fred["robots"] = None
        except Exception as error:
            _resultado_fred["robots"] = error
    if _resultado_fred["robots"] is not None:
        raise _resultado_fred["robots"]


def series_fred(series):
    """Descarga series mensuales completas de FRED: una fila por dato (serie, fecha, valor).

    series es un diccionario id de FRED -> descripción (solo para la pantalla),
    por ejemplo {"GS10": "bono del Tesoro a 10 años"}.
    Se piden desde que existen (TB3MS desde 1934) y los valores quedan como
    texto, tal como llegan: si algún mes viene sin dato, la limpieza decide
    qué hacer.
    """
    _revisar_robots_fred()
    partes = []
    for serie, descripcion in series.items():
        texto = descargar("GET", URL_FRED, params={"id": serie}).text
        df = pd.read_csv(io.StringIO(texto), dtype=str, keep_default_na=False)
        if list(df.columns) != ["observation_date", serie]:
            raise FuenteNoDisponible(
                f"El archivo de {serie} no trae las columnas esperadas "
                f"(observation_date y {serie}): FRED pudo cambiar su formato.")
        if df.empty:
            raise FuenteNoDisponible(f"FRED respondió, pero sin datos de {serie}.")
        partes.append(pd.DataFrame({"serie": serie,
                                    "fecha": df["observation_date"],
                                    "valor": df[serie]}))
        print(f"   {serie} ({descripcion}): {len(df)} meses, de "
              f"{df['observation_date'].iloc[0][:7]} a {df['observation_date'].iloc[-1][:7]}.")
    return pd.concat(partes, ignore_index=True)
