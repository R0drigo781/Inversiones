"""
API del Banco Central Europeo (BCE): euro contra el peso, la libra y el yen.

Fuente: Banco Central Europeo, https://data.ecb.europa.eu
El BCE permite reutilizar sus datos citando la fuente.

Sirve para pasar a pesos los precios de las empresas que cotizan en euros
(Alemania, Francia, Países Bajos, Italia, España, Bélgica, Finlandia), en
libras (Londres) o en yenes (Tokio, Nikkei 225).

El BCE publica cada día hábil sus tipos de cambio oficiales de referencia: cuántas
unidades de otra moneda vale un euro. Tiene datos desde 1999 para el peso, la
libra y el yen. Banxico solo publica el euro, la libra y el yen desde 2018, y
Yahoo desde finales de 2003 y 2004, por eso se usa el BCE. El peso por libra y
por yen se calcula en la limpieza a partir de estas series.

Es una API pública: no necesita token y se hace una sola petición para las
tres monedas.

Salida: data/crudo/apoyo/bce_divisas.csv con moneda, fecha, unidades_por_euro.
Los valores se guardan tal como los entrega el BCE.
"""
import io

import pandas as pd

from apoyo import FECHA_FIN, FECHA_INICIO, FuenteNoDisponible, descargar, procesar_fuente

# Serie de tipos de cambio del BCE (EXR): diaria (D), contra el euro (EUR),
# tipo de referencia (SP00) y promedio o valor estándar (A). "+" pide varias
# monedas en la misma consulta.
MONEDAS = ["MXN", "GBP", "JPY"]
URL_BCE = ("https://data-api.ecb.europa.eu/service/data/EXR/"
           f"D.{'+'.join(MONEDAS)}.EUR.SP00.A")
ARCHIVO = "bce_divisas"


def extraer_bce():
    """API: tipo de cambio diario del euro contra el peso, la libra y el yen."""
    def obtener():
        """Descarga los tipos de cambio y los regresa como tabla: moneda, fecha y unidades_por_euro.

        Una sola petición trae las 3 monedas. Si el BCE cambió los nombres de sus columnas,
        lanza FuenteNoDisponible y procesar_fuente() usa el archivo guardado.
        """
        respuesta = descargar("GET", URL_BCE, params={
            "format": "csvdata", "startPeriod": FECHA_INICIO, "endPeriod": FECHA_FIN})
        crudo = pd.read_csv(io.StringIO(respuesta.text), dtype=str, keep_default_na=False)
        faltan = {"CURRENCY", "TIME_PERIOD", "OBS_VALUE"} - set(crudo.columns)
        if faltan:
            raise FuenteNoDisponible(f"El BCE cambió el formato: faltan las columnas {faltan}.")
        df = crudo.rename(columns={"CURRENCY": "moneda", "TIME_PERIOD": "fecha",
                                   "OBS_VALUE": "unidades_por_euro"})
        df = df[["moneda", "fecha", "unidades_por_euro"]]
        for moneda in MONEDAS:
            grupo = df[df["moneda"] == moneda]
            if grupo.empty:
                print(f"   {moneda} por euro: 0 días  <- AVISO: llegó vacía")
            else:
                print(f"   {moneda} por euro: {len(grupo)} días, del {grupo['fecha'].min()} "
                      f"al {grupo['fecha'].max()}.")
        return df

    return procesar_fuente(ARCHIVO, "euro contra peso, libra y yen (API del BCE)", obtener)
