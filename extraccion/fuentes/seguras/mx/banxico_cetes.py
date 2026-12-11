"""API Banxico SIE: tasas de CETES, la inversión segura de México.

Fuente: Banco de México, https://www.banxico.org.mx/SieAPIRest/service/v1/
"""
from apoyo import procesar_fuente
from fuentes.compartidas import consultar_banxico

# Tasa de la subasta semanal de cada plazo. Claves verificadas en el cuadro
# CF107 del SIE el 10/11/2026.
SERIES_CETES = {
    "SF43936": "cetes_28",
    "SF43939": "cetes_91",
    "SF43942": "cetes_182",
    "SF43945": "cetes_364",
}


def extraer_banxico_cetes():
    """API: tasas de CETES a 28, 91, 182 y 364 días.

    El plazo de 364 días no se subasta todas las semanas, por eso trae menos
    registros que los demás.
    """
    return procesar_fuente("banxico_cetes", "CETES desde la API de Banxico",
                           lambda: consultar_banxico(SERIES_CETES))
