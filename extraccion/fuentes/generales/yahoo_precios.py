"""
Yahoo Finance con yfinance: historial de precios mensuales de las empresas.

AVISO: los términos de uso de Yahoo restringen el acceso automatizado y el
almacenamiento de sus datos. Esta fuente se usa con autorización del docente,
solo con fines académicos y sin redistribuir los datos. Por eso la carpeta
data/ está en .gitignore.

Medidas para hacer la menor cantidad de peticiones posible:
  - Precios mensuales (no diarios), ajustados por dividendos y splits.
  - Lotes de 25 tickers con yf.download, sin hilos en paralelo, y una pausa
    aleatoria de 5 a 10 segundos entre lotes.
  - No se usa Ticker.info ni otras funciones de una petición por empresa.
  - Caché (desde el 25/11/2026): una empresa
    está al día si su CSV ya tiene el último mes completo (el 25/11/2026,
    octubre de 2026). Solo se piden las que no lo tengan, y a cada una se le
    baja su historial COMPLETO desde 2000-12, que reemplaza al anterior.
    Por qué completo y no solo los meses nuevos: con auto_adjust=True, Yahoo
    vuelve a ajustar todos los precios pasados cada vez que hay un dividendo
    o un split. Pegar solo los meses nuevos perdería ese ajuste, y corregirlo
    aquí sería cambiar datos en la extracción. El tiempo es casi el mismo:
    yfinance hace una petición por empresa, pida 1 mes o 26 años.
  - El mes en curso no se guarda: su precio cambia cada día.
  - Las empresas que se revisaron este mes y que Yahoo no tiene al día (las
    que dejaron de cotizar o no regresaron datos aunque Yahoo sí respondió)
    se anotan en el registro para no volver a pedirlas hasta el siguiente mes.
  - Si Yahoo limita las consultas (error 429), se reintenta hasta 3 veces
    esperando 30, 60 y 120 segundos. Si sigue fallando, se detiene Yahoo, se
    guarda lo descargado y se usan los datos anteriores para lo que falte.
  - Si se cae internet (25/11/2026, fase 7): yfinance no lanza un error, solo
    dice que la empresa "possibly delisted", igual que con una que de verdad
    no tiene datos. Por eso SesionContada cuenta las peticiones de precios que
    fallaron por la conexión. Si faltaron empresas y hubo esos fallos, es "No
    hubo conexión con Yahoo":
      - si ya se bajó algún lote en esta ejecución (internet se cayó a la
        mitad), se reintenta igual que con el límite;
      - si no (no hay internet desde el principio), se detiene sin esperar.
    Las que faltan quedan "sin intentar": no se anotan como revisadas, se
    avisa (respaldo_parcial) y la siguiente vez se vuelven a pedir.
  - Empresas sin ningún precio (30/11/2026): si una de las que quedaron "sin
    intentar" tampoco tiene precios guardados (la primera vez no hay nada
    guardado), no entraría al análisis. Se anota en el registro
    (empresas_sin_datos) y extraccion/main.py termina con 1: el lanzador
    reintenta la descarga, que solo pide las que faltan. Así una descarga
    cortada a la mitad nunca llega incompleta al análisis.
Nota: aunque se pida un lote, yfinance hace por dentro al menos una
petición por empresa. El contador de este archivo cuenta las peticiones
reales.

Tickers: columna ticker_yahoo de data/crudo/apoyo/wikipedia_empresas.csv.
Salida:
  - data/crudo/generales/yahoo_precios_mensuales.csv: ticker, fecha, precio_ajustado, volumen
  - data/crudo/generales/yahoo_fallidos.csv: tickers que no regresaron datos

Al terminar se avisa qué empresas tienen saltos de precio sospechosos
(revision_saltos.py). Los datos se guardan sin cambios; la corrección se
hace en la limpieza.
"""
import logging
import random
import time
from typing import NamedTuple

import pandas as pd
import yfinance as yf
from curl_cffi import requests as curl_requests
from curl_cffi.requests.exceptions import RequestException

from apoyo import (INICIO_MES_ACTUAL, ULTIMO_MES_COMPLETO, FuenteNoDisponible,
                   anotar, avisar, guardar, procesar_fuente, registro_anterior,
                   ruta_crudo)
from fuentes.generales.revision_saltos import revisar_saltos

# ----------------------------------------------------------------------
# Configuración
# ----------------------------------------------------------------------
# Desde diciembre de 2000: el rendimiento de 2001 compara diciembre de 2001
# contra diciembre de 2000. Solo se pide ese mes de 2000 para no descargar de más.
FECHA_INICIO_YAHOO = "2000-12-01"  # hasta hoy
TAMANO_LOTE = 25
PAUSA_ENTRE_LOTES = (5, 10)  # segundos, al azar
ESPERAS_REINTENTO = [30, 60, 120]  # segundos
ARCHIVO = "yahoo_precios_mensuales"
ARCHIVO_FALLIDOS = "yahoo_fallidos"
# Textos con los que yfinance avisa que Yahoo limitó las consultas.
SENALES_BLOQUEO = ("Rate limit", "Too Many Requests", "429")
# Motivos para reintentar o detener Yahoo (salen en pantalla y en el registro).
LIMITE = "Yahoo limitó las consultas"
SIN_CONEXION = "No hubo conexión con Yahoo"
# Las peticiones de precios llevan esto en su dirección (".../v8/finance/chart/AAPL").
# Las de "cookie/crumb" no cuentan: si fallan, yfinance sigue sin ellas.
URL_PRECIOS = "/finance/chart/"


class SesionContada(curl_requests.Session):
    """Sesión que usa yfinance, con un contador de peticiones reales a Yahoo.

    También cuenta las peticiones de precios que fallaron por la conexión
    (errores_conexion). yfinance atrapa esos errores y solo dice "possibly
    delisted"; con este contador se distingue "no hubo internet" de "la
    empresa no tiene datos". descargar_lote() lo reinicia en cada intento.
    Desde el 28/11/2026 cada sesión lleva sus propios contadores (antes eran de la
    clase y cada fuente tenía que reiniciarlos a mano). yfinance usa la sesión que se le
    pasa en cada yf.download(), así que cuentan lo de esa fuente.
    """

    def __init__(self, *args, **kwargs):
        """Crea la sesión de curl_cffi (los mismos argumentos) con sus dos contadores en cero."""
        super().__init__(*args, **kwargs)
        self.peticiones = 0
        self.errores_conexion = 0

    def request(self, method, url, *args, **kwargs):
        """Hace la petición (como curl_cffi) y la cuenta; si falla la conexión, cuenta el fallo."""
        self.peticiones += 1
        try:
            return super().request(method, url, *args, **kwargs)
        except RequestException:
            if URL_PRECIOS in str(url):
                self.errores_conexion += 1
            raise


class RegistroErrores(logging.Handler):
    """Guarda los errores de yfinance en lugar de imprimirlos en consola."""

    def __init__(self):
        """Empieza sin mensajes y solo recibe los de nivel ERROR."""
        super().__init__(logging.ERROR)
        self.mensajes = []

    def emit(self, registro):
        """Guarda el texto de un error de yfinance (logging llama a este método con cada uno)."""
        self.mensajes.append(registro.getMessage())


class YahooBloqueado(Exception):
    """Yahoo sigue limitando (o sin conexión) después de los reintentos. Lleva lo ya descargado."""

    def __init__(self, motivo, datos):
        """motivo: LIMITE, SIN_CONEXION u otro error; datos: lo que sí se alcanzó a descargar."""
        super().__init__(motivo)
        self.datos = datos


def preparar_registro():
    """Redirige los mensajes de yfinance a un registro propio."""
    registro = RegistroErrores()
    logger = logging.getLogger("yfinance")
    logger.handlers = [registro]
    logger.propagate = False
    logger.setLevel(logging.ERROR)
    return registro


def a_formato_largo(datos, tickers):
    """Pasa la tabla de yfinance a filas: ticker, fecha, precio_ajustado, volumen."""
    partes = []
    if datos is None or datos.empty:
        return pd.DataFrame(columns=["ticker", "fecha", "precio_ajustado", "volumen"])
    disponibles = set(datos.columns.get_level_values(0))
    for ticker in tickers:
        if ticker not in disponibles or "Close" not in datos[ticker]:
            continue
        serie = datos[ticker][["Close", "Volume"]].dropna(subset=["Close"])
        if serie.empty:
            continue
        partes.append(pd.DataFrame({
            "ticker": ticker,
            "fecha": serie.index.strftime("%Y-%m-%d"),
            "precio_ajustado": serie["Close"].to_numpy(),
            "volumen": serie["Volume"].to_numpy(),
        }))
    if not partes:
        return pd.DataFrame(columns=["ticker", "fecha", "precio_ajustado", "volumen"])
    return pd.concat(partes, ignore_index=True)


def descargar_lote(lote, sesion, registro, inicio=FECHA_INICIO_YAHOO,
                   reintentar_sin_conexion=False):
    """Descarga un lote desde la fecha indicada. Devuelve (datos, tickers sin datos).

    Si Yahoo limita, reintenta solo los tickers que faltaron, con espera
    creciente. Si faltaron tickers porque no hubo conexión, hace lo mismo
    solo si reintentar_sin_conexion es True (ya se bajó algo en esta
    ejecución: internet se cayó a la mitad); si es False, no espera. Si
    después de los reintentos sigue el problema, lanza YahooBloqueado con lo
    ya descargado.
    También la usa yahoo_bitcoin.py, con otra fecha de inicio (y sin
    reintentar si no hay conexión).
    """
    pendientes = list(lote)
    obtenidos = []
    for intento in range(len(ESPERAS_REINTENTO) + 1):
        registro.mensajes.clear()
        sesion.errores_conexion = 0
        try:
            datos = yf.download(pendientes, start=inicio,
                                interval="1mo", auto_adjust=True,
                                threads=False, progress=False,
                                group_by="ticker", session=sesion)
            problema = None
            if any(senal in mensaje for mensaje in registro.mensajes for senal in SENALES_BLOQUEO):
                problema = LIMITE
            elif sesion.errores_conexion:
                problema = SIN_CONEXION
        except Exception as error:  # yfinance puede fallar de muchas formas: se reintenta igual
            datos, problema = None, f"Error al consultar Yahoo ({error!r})"

        largo = a_formato_largo(datos, pendientes)
        obtenidos.append(largo)
        recibidos = set(largo["ticker"])
        pendientes = [ticker for ticker in pendientes if ticker not in recibidos]
        if problema is None or not pendientes:
            return pd.concat(obtenidos, ignore_index=True), pendientes
        if problema == SIN_CONEXION and not reintentar_sin_conexion:
            break  # no hay internet desde el principio: no tiene caso esperar
        if intento < len(ESPERAS_REINTENTO):
            espera = ESPERAS_REINTENTO[intento]
            print(f"   {problema}. Reintento {intento + 1} de "
                  f"{len(ESPERAS_REINTENTO)} en {espera} segundos...")
            time.sleep(espera)
    raise YahooBloqueado(problema, pd.concat(obtenidos, ignore_index=True))


def leer_csv(nombre):
    """Lee un CSV de data/crudo/ como texto. Devuelve None si no existe."""
    ruta = ruta_crudo(nombre)
    if not ruta.exists():
        return None
    return pd.read_csv(ruta, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def sin_mes_en_curso(df):
    """Quita las filas del mes en curso (incompleto): su precio cambia cada día.

    Las fechas mensuales de Yahoo son el día 1 de cada mes; a veces el último
    renglón trae la fecha de hoy. Las dos quedan fuera con esta comparación.
    """
    if df is None:
        return None
    return df[df["fecha"].astype(str) < INICIO_MES_ACTUAL].reset_index(drop=True)


def cache_util(previo):
    """True si el CSV guardado sirve como caché: existe y empieza en FECHA_INICIO_YAHOO.

    Si se cambió la fecha de inicio, la caché vieja no sirve y se descarga todo.
    """
    if previo is None or previo.empty:
        return False
    if previo["fecha"].min() > FECHA_INICIO_YAHOO:
        print(f"   La caché empieza en {previo['fecha'].min()} y se pide desde "
              f"{FECHA_INICIO_YAHOO}: se descarga todo de nuevo.")
        return False
    return True


def revisadas_este_mes():
    """Empresas ya revisadas para el último mes completo que Yahoo no tiene al día.

    Vienen del registro de la ejecución anterior. Si el registro es de otro
    mes, la lista ya no vale y se vuelven a pedir.
    """
    anterior = registro_anterior(ARCHIVO)
    if anterior.get("mes_completo") != ULTIMO_MES_COMPLETO:
        return set()
    return set(anterior.get("revisadas_sin_mes_completo", []))


class Pedido(NamedTuple):
    """Qué empresas hay que pedir a Yahoo (lo decide empresas_por_pedir)."""
    tickers: list        # todas las empresas de los índices
    pendientes: list     # las que se van a pedir ahora
    ya_revisadas: set    # las que ya se pidieron este mes y Yahoo no tenía al día
    usar_cache: bool     # True si lo guardado sirve como caché


class Descarga(NamedTuple):
    """Lo que dejó la descarga por lotes (descargar_en_lotes)."""
    nuevos: list           # tablas descargadas: el historial completo de cada empresa
    fallidos: list         # tickers que Yahoo no regresó aunque sí respondió
    sin_intentar: list     # tickers que no se alcanzaron a pedir (límite o sin conexión)
    motivo_parada: str     # por qué se detuvo ("" si terminó todos los lotes)
    lotes: int             # cuántos lotes se armaron
    segundos: float        # cuánto tardó
    peticiones: int        # peticiones reales a Yahoo


def empresas_por_pedir(previo):
    """Decide qué empresas pedir a Yahoo. Devuelve un Pedido.

    Con caché (lo guardado empieza en FECHA_INICIO_YAHOO), solo las que no tienen el último
    mes completo y no se revisaron ya este mes; sin caché, todas.
    """
    empresas = leer_csv("wikipedia_empresas")
    if empresas is None:
        raise FuenteNoDisponible("Falta la lista de empresas de Wikipedia, así que no se "
                                 "supo qué pedir.")
    tickers = sorted(set(empresas["ticker_yahoo"]) - {""})
    if not cache_util(previo):
        print(f"   Se descargarán {len(tickers)} tickers.")
        return Pedido(tickers, tickers, set(), usar_cache=False)
    ultimo = previo.groupby("ticker")["fecha"].max()
    ya_revisadas = revisadas_este_mes()
    pendientes = [ticker for ticker in tickers
                  if ultimo.get(ticker, "") < ULTIMO_MES_COMPLETO and ticker not in ya_revisadas]
    al_dia = sum(ultimo.get(ticker, "") >= ULTIMO_MES_COMPLETO for ticker in tickers)
    print(f"   {al_dia} de {len(tickers)} empresas ya tienen datos hasta "
          f"{ULTIMO_MES_COMPLETO[:7]}; {len(ya_revisadas & set(tickers))} ya se revisaron este "
          f"mes sin tenerlo. Se piden {len(pendientes)} (con su historial completo).")
    return Pedido(tickers, pendientes, ya_revisadas, usar_cache=True)


def descargar_en_lotes(pendientes):
    """Pide a Yahoo las empresas pendientes en lotes de TAMANO_LOTE, con pausa entre lotes.

    Si Yahoo sigue limitando (o se fue la conexión) después de los reintentos de
    descargar_lote(), se detiene: lo que faltó queda en sin_intentar y se pedirá la
    siguiente vez. Devuelve una Descarga.
    """
    lotes = [pendientes[i:i + TAMANO_LOTE] for i in range(0, len(pendientes), TAMANO_LOTE)]
    registro = preparar_registro()
    sesion = SesionContada(impersonate="chrome")
    inicio = time.time()
    nuevos, fallidos, sin_intentar = [], [], []
    motivo_parada = ""
    algo_descargado = False  # si ya bajó algo, un fallo de conexión se reintenta
    for numero, lote in enumerate(lotes, start=1):
        if numero > 1:
            time.sleep(random.uniform(*PAUSA_ENTRE_LOTES))
        try:
            datos, sin_datos = descargar_lote(lote, sesion, registro,
                                              reintentar_sin_conexion=algo_descargado)
        except YahooBloqueado as bloqueo:
            nuevos.append(bloqueo.datos)
            descargados = set(bloqueo.datos["ticker"])
            sin_intentar = ([ticker for ticker in lote if ticker not in descargados]
                            + [ticker for siguiente in lotes[numero:] for ticker in siguiente])
            motivo_parada = str(bloqueo)
            print(f"   {bloqueo}. Se detiene Yahoo: quedan {len(sin_intentar)} tickers "
                  "sin descargar; se pedirán la siguiente vez.")
            break
        nuevos.append(datos)
        fallidos += sin_datos
        algo_descargado = algo_descargado or not datos.empty
        print(f"   Lote {numero} de {len(lotes)}: {len(lote) - len(sin_datos)} con datos, "
              f"{len(sin_datos)} sin datos.")
    return Descarga(nuevos, fallidos, sin_intentar, motivo_parada, len(lotes),
                    time.time() - inicio, sesion.peticiones)


def juntar_con_guardado(pedido, descarga, previo):
    """Junta lo descargado con lo guardado. Devuelve la tabla completa, ordenada.

    Lo descargado (sin el mes en curso) es el historial completo de cada empresa y
    reemplaza por completo a lo guardado de ella. De lo guardado se conservan las que ya
    estaban al día, las que Yahoo no regresó esta vez y las que no se alcanzaron a pedir.
    Las que ya no están en ningún índice se quitan, igual que en una descarga desde cero.
    """
    sin_intentar = set(descarga.sin_intentar)
    partes = [sin_mes_en_curso(parte.astype(str)) for parte in descarga.nuevos
              if parte is not None and not parte.empty]
    con_datos_nuevos = set().union(*(set(parte["ticker"]) for parte in partes))
    if previo is not None:
        if pedido.usar_cache:
            conservar = (previo["ticker"].isin(pedido.tickers)
                         & ~previo["ticker"].isin(con_datos_nuevos))
        else:
            conservar = previo["ticker"].isin(sin_intentar)
        respaldo = previo[conservar]
        sin_respuesta = (set(respaldo["ticker"]) & set(pedido.pendientes)) - sin_intentar
        if sin_respuesta:
            print(f"   Yahoo no regresó datos nuevos de {len(sin_respuesta)} empresas: "
                  "se conservan sus datos guardados.")
        if sin_intentar & set(respaldo["ticker"]):
            print(f"   Se usaron los datos guardados anteriormente para "
                  f"{len(sin_intentar & set(respaldo['ticker']))} tickers sin intentar.")
        partes.append(respaldo)
    partes = [parte for parte in partes if not parte.empty]
    if not partes:
        raise FuenteNoDisponible("Yahoo no regresó ningún dato.")
    return (pd.concat(partes, ignore_index=True)
            .drop_duplicates(["ticker", "fecha"], keep="first")
            .sort_values(["ticker", "fecha"]).reset_index(drop=True))


def numero_de_empresas(cuantas):
    """El número con la palabra en singular o plural: "1 empresa", "836 empresas"."""
    return f"{cuantas} empresa" if cuantas == 1 else f"{cuantas} empresas"


def empresas_sin_ningun_dato(sin_intentar, precios):
    """Las empresas que no se alcanzaron a pedir y de las que tampoco hay precios guardados.

    La primera vez no hay nada guardado: si Yahoo se corta a la mitad, esas empresas no
    entrarían al análisis (30/11/2026). Ejemplo: de 935 empresas, Yahoo dio 99 y se cortó;
    las otras 836 quedan "sin intentar" y sin ningún precio. Con precios guardados (otro
    mes), la empresa sigue con ellos y no cuenta aquí.
    """
    return sorted(set(sin_intentar) - set(precios["ticker"]))


def frase_sin_intentar(sin_intentar, sin_ningun_dato, porque):
    """Qué no se alcanzó a pedir, para el registro y los avisos del lanzador.

    Separa las empresas sin ningún precio ("sin descargar") de las que tienen precios
    guardados ("sin actualizar"). Ejemplo: (836, 836, "no hubo conexión con Yahoo") ->
    "836 empresas sin descargar porque no hubo conexión con Yahoo".
    """
    partes = []
    if sin_ningun_dato:
        partes.append(f"{numero_de_empresas(sin_ningun_dato)} sin descargar")
    if sin_intentar > sin_ningun_dato:
        partes.append(f"{numero_de_empresas(sin_intentar - sin_ningun_dato)} sin actualizar")
    return f"{' y '.join(partes)} porque {porque}"


def anotar_resultado(pedido, descarga, df):
    """Guarda yahoo_fallidos.csv, anota en el registro qué se revisó e imprime el resumen.

    Sin datos: se pidieron (ahora o antes este mes) y no hay ni un precio. Las revisadas
    este mes que siguen sin el último mes completo no se vuelven a pedir hasta el mes
    siguiente (revisadas_sin_mes_completo). empresas_sin_datos (30/11/2026): cuántas
    quedaron sin pedir y sin ningún precio guardado; si son más de 0, la extracción
    termina con 1 (extraccion/main.py).
    """
    sin_intentar = set(descarga.sin_intentar)
    con_datos = set(df["ticker"])
    todos_fallidos = sorted(ticker for ticker in pedido.tickers
                            if ticker not in con_datos and ticker not in sin_intentar)
    guardar(pd.DataFrame({"ticker": todos_fallidos}), ARCHIVO_FALLIDOS)

    ultimo_final = df.groupby("ticker")["fecha"].max()
    intentadas = set(pedido.pendientes) - sin_intentar
    revisadas = sorted(ticker for ticker in (pedido.ya_revisadas | intentadas) & set(pedido.tickers)
                       if ultimo_final.get(ticker, "") < ULTIMO_MES_COMPLETO)
    sin_ningun_dato = empresas_sin_ningun_dato(sin_intentar, df)
    anotar(ARCHIVO, mes_completo=ULTIMO_MES_COMPLETO, empresas_pedidas=len(intentadas),
           sin_intentar=len(descarga.sin_intentar), empresas_sin_datos=len(sin_ningun_dato),
           revisadas_sin_mes_completo=revisadas)
    if descarga.sin_intentar:  # Yahoo limitó o no hubo conexión
        porque = {LIMITE: "Yahoo limitó las consultas",
                  SIN_CONEXION: "no hubo conexión con Yahoo"}.get(descarga.motivo_parada,
                                                                "falló la consulta a Yahoo")
        anotar(ARCHIVO, respaldo_parcial=[frase_sin_intentar(len(sin_intentar),
                                                             len(sin_ningun_dato), porque)])

    al_dia = sum(ultimo_final.get(ticker, "") >= ULTIMO_MES_COMPLETO for ticker in pedido.tickers)
    print(f"   Tickers con datos: {len(con_datos)} de {len(pedido.tickers)} "
          f"({al_dia} con datos hasta {ULTIMO_MES_COMPLETO[:7]}). Sin datos: "
          f"{len(todos_fallidos)}. Sin intentar: {len(descarga.sin_intentar)}.")
    if sin_ningun_dato:
        print(f"   {numero_de_empresas(len(sin_ningun_dato))} todavía no "
              f"{'tiene' if len(sin_ningun_dato) == 1 else 'tienen'} ningún precio guardado.")
    print(f"   Peticiones a Yahoo: {descarga.peticiones} en {descarga.lotes} lotes. "
          f"Tiempo: {descarga.segundos / 60:.1f} minutos.")


def extraer_yahoo():
    """API (yfinance): precios mensuales ajustados de las empresas de Wikipedia.

    Cuatro pasos: decidir qué pedir, descargar por lotes, juntar con lo guardado y anotar
    el resultado. Si algo falla, procesar_fuente() usa el archivo guardado.
    """
    def obtener():
        """Los 4 pasos de la descarga; regresa la tabla completa de precios de las empresas."""
        previo = sin_mes_en_curso(leer_csv(ARCHIVO))
        pedido = empresas_por_pedir(previo)
        descarga = descargar_en_lotes(pedido.pendientes)
        df = juntar_con_guardado(pedido, descarga, previo)
        anotar_resultado(pedido, descarga, df)
        return df

    df = procesar_fuente(ARCHIVO, "precios mensuales desde Yahoo Finance", obtener)
    sospechosos = revisar_saltos(df)
    if sospechosos:
        avisar(f"{len(sospechosos)} empresas con saltos de precio sospechosos "
               f"(se corrigen en la limpieza): {', '.join(sospechosos)}")
    return df
