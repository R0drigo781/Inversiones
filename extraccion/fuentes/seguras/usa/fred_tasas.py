"""CSV de FRED: tasas mensuales de los bonos del gobierno de EE.UU., la inversión segura del mundo.

Desde el 26/11/2026 (fase M1 del análisis mensual). Damodaran solo da el
rendimiento de cada AÑO; con estas tasas, la limpieza estima el de cada MES:
  - TB3MS (T-Bill a 3 meses, desde 1934): rendimiento del mes = tasa ÷ 1200.
  - GS10 (bono del Tesoro a 10 años, desde 1953): con la fórmula de
    Damodaran, a partir de la tasa del mes anterior y la del mes.
Comparadas con Damodaran (juntando los 12 meses de cada año, de 2001 a 2025),
se alejan en promedio 0.02 y 1.52 puntos.

Fuente: FRED, Federal Reserve Bank of St. Louis,
https://fred.stlouisfed.org/graph/fredgraph.csv?id=TB3MS (público, sin token).
Salida: data/crudo/seguras/fred_tasas_seguras.csv con serie, fecha y valor
(tasa anual en %, tal como la publica FRED).
"""
from apoyo import procesar_fuente
from fuentes.compartidas import series_fred

SERIES = {"TB3MS": "T-Bill a 3 meses", "GS10": "bono del Tesoro a 10 años"}


def extraer_fred_tasas():
    """CSV público de FRED: tasa mensual del T-Bill a 3 meses y del bono a 10 años."""
    return procesar_fuente("fred_tasas_seguras",
                           "tasas mensuales de los bonos del gobierno de EE.UU. (FRED)",
                           lambda: series_fred(SERIES))
