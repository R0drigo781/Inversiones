"""API de la OCDE: precios de acciones. Fuente: OCDE, licencia CC BY 4.0.

Se piden seis bolsas: México (MEX), EE.UU. (USA), Reino Unido (GBR), Alemania
(DEU), zona euro de 20 países (EA20) y Japón (JPN). Las cuatro últimas se agregaron
el 23/11/2026 para reemplazar a las "canastas" de empresas, que tenían sesgo de
supervivencia: el índice oficial sí incluye a las empresas que después quebraron.
"""
from io import StringIO

import pandas as pd

from apoyo import FECHA_FIN, FECHA_INICIO, descargar, procesar_fuente

# Conjunto de datos "Financial market". Orden de los filtros de la consulta:
# país . frecuencia . medida . unidad . (los otros cinco, sin filtrar)
URL_OCDE = ("https://sdmx.oecd.org/public/rest/data/"
            "OECD.SDD.STES,DSD_STES@DF_FINMARK,/MEX+USA+GBR+DEU+EA20+JPN.M.SHARE.IX.....")
PARAMETROS_OCDE = {
    "startPeriod": FECHA_INICIO[:7],
    "endPeriod": FECHA_FIN[:7],
    "dimensionAtObservation": "AllDimensions",
    "format": "csvfilewithlabels",
}


def extraer_ocde():
    """API: índice mensual de precios de acciones de seis bolsas (2015 = 100).

    Es un índice de precio, sin dividendos, a diferencia del S&P 500 de
    Damodaran. Hay que aclararlo en el reporte. Fuente: OCDE, CC BY 4.0.
    """
    def obtener():
        """Descarga las 6 bolsas en una sola consulta y muestra cuántos meses trae cada país."""
        texto = descargar("GET", URL_OCDE, params=PARAMETROS_OCDE).text
        df = pd.read_csv(StringIO(texto), dtype=str, keep_default_na=False)
        for pais, grupo in df.groupby("REF_AREA"):
            print(f"   {pais}: {len(grupo)} meses (de {grupo['TIME_PERIOD'].min()}"
                  f" a {grupo['TIME_PERIOD'].max()})")
        return df

    return procesar_fuente("oecd_acciones",
                           "bolsas de México, EE.UU., Reino Unido, Alemania, zona euro y Japón desde la OCDE", obtener)
