"""
Yahoo Finance con yfinance: S&P 500 con dividendos (^SP500TR) y oro (GLD), mensuales.

AVISO: los términos de uso de Yahoo restringen el acceso automatizado y el
almacenamiento de sus datos. Esta fuente se usa con autorización del docente,
solo con fines académicos y sin redistribuir los datos. Por eso la carpeta
data/ está en .gitignore.

Para qué (26/11/2026, fase M1 del análisis mensual): Damodaran solo da el
rendimiento de cada AÑO del S&P 500 y del oro. Con los precios mensuales de
Yahoo se mide el riesgo mes a mes. Comparados con Damodaran (juntando los 12
meses de cada año), se alejan en promedio 0.19 puntos (^SP500TR, de 2001 a
2025) y 0.96 puntos (GLD, de 2005 a 2025).
  - ^SP500TR: el índice S&P 500 con los dividendos reinvertidos, desde 1988.
  - GLD: un fondo que guarda oro físico; existe desde noviembre de 2004, así
    que el oro se analiza desde 2005 (decisión del 25/11/2026).
  Se descartaron GC=F (oro a futuro: le faltan 45 de 312 meses) y los fondos
  de bonos y de bienes raíces.

Mismas reglas de bajo riesgo que yahoo_precios.py, reutilizando sus
funciones: un lote aparte de 2 tickers, precio mensual ajustado, sin hilos en
paralelo, una pausa de 5 a 10 segundos antes del lote, reintentos con espera
de 30, 60 y 120 segundos y sin Ticker.info.

Caché (desde el 26/11/2026): si los 2 tickers ya
tienen el último mes completo, no se consulta a Yahoo. Si a alguno le falta,
se piden LOS 2 con su historial completo desde 2000-12, que reemplaza al
guardado. Se piden juntos para que el archivo quede siempre con el mismo
formato: pandas escribe el volumen de GLD como 49631500.0 si se baja junto con
^SP500TR (GLD no existe de 2000 a 2004, y esos huecos lo vuelven decimal) y
como 49631500 si se baja solo. Los datos son los mismos, pero el texto
cambiaría y la extracción diría "nuevo" sin serlo (visto el 26/11/2026).
El mes en curso no se guarda. Si Yahoo no regresa un ticker, se conservan sus
datos guardados; si a ese le faltaba el último mes, se avisa
(respaldo_parcial). Si no tiene datos guardados, la fuente usa su respaldo
completo o se queda "sin datos".

Salida: data/crudo/generales/yahoo_indices.csv con ticker, fecha, precio_ajustado, volumen.
"""
import random
import time

import pandas as pd

from apoyo import ULTIMO_MES_COMPLETO, FuenteNoDisponible, anotar, procesar_fuente
from fuentes.generales.yahoo_precios import (LIMITE, PAUSA_ENTRE_LOTES, SIN_CONEXION,
                                             SesionContada, YahooBloqueado, descargar_lote,
                                             leer_csv, preparar_registro, sin_mes_en_curso)

# Ticker de Yahoo -> nombre para la pantalla y los avisos ("oro (GLD)").
TICKERS = {"^SP500TR": "S&P 500 con dividendos", "GLD": "oro"}
ARCHIVO = "yahoo_indices"
COLUMNAS = ["ticker", "fecha", "precio_ajustado", "volumen"]


def _por_que(motivo):
    """Frase de por qué un ticker no se actualizó, para los avisos."""
    return {LIMITE: "Yahoo limitó las consultas",
            SIN_CONEXION: "no hubo conexión con Yahoo"}.get(motivo, "Yahoo no regresó sus datos")


def extraer_indices():
    """API (yfinance): precio mensual ajustado del S&P 500 con dividendos y del oro (GLD)."""
    def obtener():
        """Regresa el S&P 500 con dividendos y el oro, sin el mes en curso.

        Si los 2 ya tienen el último mes completo, no consulta a Yahoo; si a alguno le falta,
        baja los 2 juntos con su historial completo. Lo nuevo reemplaza a lo guardado de cada
        ticker; el que Yahoo no regresa conserva lo guardado y se avisa (respaldo_parcial). Si
        alguno se queda sin nada, lanza FuenteNoDisponible.
        """
        previo = sin_mes_en_curso(leer_csv(ARCHIVO))
        if previo is None:
            previo = pd.DataFrame(columns=COLUMNAS)
        previo = previo[previo["ticker"].isin(TICKERS)]
        ultimo = previo.groupby("ticker")["fecha"].max()
        mes = ULTIMO_MES_COMPLETO[:7]
        pendientes = [t for t in TICKERS if ultimo.get(t, "") < ULTIMO_MES_COMPLETO]
        if not pendientes:
            print(f"   Ya tienen datos hasta {mes}: no se volvió a consultar a Yahoo.")
            df = previo
        else:
            print(f"   Les falta {mes}: {', '.join(pendientes)}. Se piden los {len(TICKERS)} "
                  "juntos, con su historial completo.")
            time.sleep(random.uniform(*PAUSA_ENTRE_LOTES))  # como entre lotes de empresas
            registro = preparar_registro()
            sesion = SesionContada(impersonate="chrome")
            inicio = time.time()
            motivo = None
            try:
                nuevos, _ = descargar_lote(list(TICKERS), sesion, registro)
            except YahooBloqueado as bloqueo:
                nuevos, motivo = bloqueo.datos, str(bloqueo)
            nuevos = sin_mes_en_curso(nuevos.astype(str))
            con_datos = set(nuevos["ticker"])
            # Lo nuevo reemplaza por completo lo guardado de ese ticker; los que
            # Yahoo no regresó se quedan con lo guardado.
            df = pd.concat([p for p in (nuevos, previo[~previo["ticker"].isin(con_datos)])
                            if not p.empty] or [previo], ignore_index=True)
            # Solo se avisa de los que necesitaban el mes nuevo y no lo recibieron.
            faltan = [t for t in pendientes if t not in con_datos]
            sin_nada = [t for t in faltan if t not in set(df["ticker"])]
            if sin_nada:  # ni lo nuevo ni lo guardado: no se puede seguir con este archivo
                if motivo == SIN_CONEXION:
                    raise FuenteNoDisponible(f"{motivo}. Revisa tu conexión a internet.")
                if motivo == LIMITE:
                    raise FuenteNoDisponible(
                        f"{motivo}. Yahoo siguió limitando después de 3 reintentos.")
                raise FuenteNoDisponible(f"Yahoo no regresó datos de {', '.join(sin_nada)}.")
            if faltan:
                nombres = ", ".join(f"{TICKERS[t]} ({t})" for t in faltan)
                print(f"   {nombres}: {_por_que(motivo)}; se conservan sus datos guardados.")
                anotar(ARCHIVO, respaldo_parcial=[f"{nombres} sin actualizar porque "
                                                  f"{_por_que(motivo)}"])
            print(f"   Peticiones a Yahoo: {sesion.peticiones}. "
                  f"Tiempo: {time.time() - inicio:.0f} segundos.")
        df = df.sort_values(["ticker", "fecha"]).reset_index(drop=True)
        for ticker, nombre in TICKERS.items():
            fechas = df.loc[df["ticker"] == ticker, "fecha"]
            print(f"   {ticker} ({nombre}): {len(fechas)} meses, "
                  f"del {fechas.min()} al {fechas.max()}.")
        return df

    return procesar_fuente(ARCHIVO, "S&P 500 con dividendos y oro (GLD) desde Yahoo Finance",
                           obtener)
