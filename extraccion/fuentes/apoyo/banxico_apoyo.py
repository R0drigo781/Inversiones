"""API Banxico SIE: tipo de cambio e inflación, datos de apoyo.

Fuente: Banco de México, https://www.banxico.org.mx/SieAPIRest/service/v1/
"""
from apoyo import procesar_fuente
from fuentes.compartidas import consultar_banxico

# SF43718: tipo de cambio FIX. SP1: INPC, verificada en el cuadro CP154 del
# SIE el 10/11/2026.
SERIES_APOYO = {
    "SF43718": "tipo_cambio_fix",
    "SP1": "inpc",
}


def extraer_banxico_apoyo():
    """API: tipo de cambio FIX, para pasar a pesos, e INPC, para medir la inflación.

    El INPC lo calcula el INEGI y Banxico lo publica en su SIE, por eso se
    obtiene de esta misma consulta.
    """
    return procesar_fuente("banxico_apoyo",
                           "dólar e inflación desde la API de Banxico",
                           lambda: consultar_banxico(SERIES_APOYO))
