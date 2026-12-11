"""
Yahoo Finance con yfinance: historial de precios mensuales de bitcoin.

AVISO: los términos de uso de Yahoo restringen el acceso automatizado y el
almacenamiento de sus datos. Esta fuente se usa con autorización del docente,
solo con fines académicos y sin redistribuir los datos. Por eso la carpeta
data/ está en .gitignore.

Usa las mismas reglas de bajo riesgo que yahoo_precios.py, reutilizando sus
funciones: precio mensual ajustado, sin hilos en paralelo, reintentos con
espera de 30, 60 y 120 segundos, y respaldo si falla.

Caché (desde el 25/11/2026): si el CSV ya tiene el último mes completo, no se
consulta a Yahoo. Si no, se baja el historial completo (igual que
las empresas). El mes en curso no se guarda.

Salida: data/crudo/generales/yahoo_bitcoin.csv con ticker, fecha, precio_ajustado, volumen.
"""
import time

from apoyo import ULTIMO_MES_COMPLETO, FuenteNoDisponible, procesar_fuente
from fuentes.generales.yahoo_precios import (SIN_CONEXION, SesionContada,
                                             YahooBloqueado, descargar_lote, leer_csv,
                                             preparar_registro, sin_mes_en_curso)

TICKER = "BTC-USD"  # precio en dólares
# Se pide desde 2010, pero Yahoo solo tiene datos desde 2014. Se guarda lo
# que regrese, sin rellenar los años faltantes.
FECHA_INICIO_BITCOIN = "2010-01-01"
ARCHIVO = "yahoo_bitcoin"


def extraer_bitcoin():
    """API (yfinance): precio mensual ajustado de bitcoin en dólares."""
    def obtener():
        """Regresa el historial de bitcoin, sin el mes en curso.

        Si lo guardado ya tiene el último mes completo, no consulta a Yahoo; si no, baja el
        historial completo. Sin conexión, o si Yahoo sigue limitando después de los
        reintentos, lanza FuenteNoDisponible (y procesar_fuente() usa el archivo guardado).
        """
        previo = sin_mes_en_curso(leer_csv(ARCHIVO))
        if previo is not None and not previo.empty and previo["fecha"].max() >= ULTIMO_MES_COMPLETO:
            print(f"   Ya tiene datos hasta {ULTIMO_MES_COMPLETO[:7]}: no se volvió a consultar a Yahoo.")
            df = previo
        else:
            registro = preparar_registro()
            sesion = SesionContada(impersonate="chrome")
            inicio = time.time()
            try:
                df, sin_datos = descargar_lote([TICKER], sesion, registro,
                                               inicio=FECHA_INICIO_BITCOIN)
            except YahooBloqueado as bloqueo:
                if str(bloqueo) == SIN_CONEXION:  # sin internet no se espera (25/11, fase 7)
                    raise FuenteNoDisponible(f"{bloqueo}. Revisa tu conexión a internet.")
                raise FuenteNoDisponible(
                    f"{bloqueo}. Yahoo siguió limitando después de 3 reintentos.")
            if sin_datos or df.empty:
                raise FuenteNoDisponible(f"Yahoo no regresó datos de {TICKER}.")
            df = sin_mes_en_curso(df)
            print(f"   Peticiones a Yahoo: {sesion.peticiones}. "
                  f"Tiempo: {time.time() - inicio:.0f} segundos.")
        print(f"   {len(df)} meses, del {df['fecha'].min()} al {df['fecha'].max()}.")
        return df

    return procesar_fuente(ARCHIVO, "precio mensual de bitcoin desde Yahoo Finance",
                           obtener)
