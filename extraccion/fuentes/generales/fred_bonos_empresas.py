"""CSV de FRED: tasa mensual de los bonos de empresas de EE.UU. (calificación Baa de Moody's).

Desde el 26/11/2026 (fase M1 del análisis mensual). Damodaran solo da el
rendimiento de cada AÑO; con esta tasa, la limpieza estima el de cada MES con
la fórmula de Damodaran (tasa del mes anterior y la del mes). Comparada con
Damodaran (juntando los 12 meses de cada año, de 2001 a 2025), se aleja en
promedio 1.25 puntos.

Fuente: FRED, Federal Reserve Bank of St. Louis,
https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAA (público, sin token).
La serie BAA es © Moody's: se usa con fines académicos y se cita.
La descarga la comparte con fuentes/seguras/usa/fred_tasas.py (compartidas.py).
Salida: data/crudo/generales/fred_bonos_empresas.csv con serie, fecha y valor
(tasa anual en %, tal como la publica FRED).
"""
from apoyo import procesar_fuente
from fuentes.compartidas import series_fred

SERIES = {"BAA": "bonos de empresas Baa"}


def extraer_fred_bonos_empresas():
    """CSV público de FRED: tasa mensual de los bonos de empresas Baa."""
    return procesar_fuente("fred_bonos_empresas",
                           "tasa mensual de los bonos de empresas de EE.UU. (FRED)",
                           lambda: series_fred(SERIES))
