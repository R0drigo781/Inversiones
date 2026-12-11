"""Scraping de Damodaran: bonos del gobierno de EE.UU., la inversión segura del mundo.

Fuente: Damodaran, NYU Stern,
https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/histretSP.html
"""
from apoyo import procesar_fuente
from fuentes.compartidas import columnas_damodaran, mostrar_anios, tabla_damodaran

# Palabras con las que se reconocen las columnas en los títulos de la tabla.
BONOS = ["T.Bill", "T. Bond"]


def extraer_damodaran_bonos():
    """Scraping: T-Bills a 3 meses (equivalentes a los CETES) y bono del Tesoro a 10 años.

    Guarda el año y, por cada bono, su rendimiento anual y su valor acumulado
    de $100, con las dos filas de títulos de la tabla original.
    """
    def obtener():
        """Toma de la tabla de Damodaran las columnas de los BONOS (la página se baja una vez)."""
        df = columnas_damodaran(tabla_damodaran(), BONOS)
        mostrar_anios(df)
        return df

    return procesar_fuente("damodaran_bonos_usa",
                           "bonos del gobierno de EE.UU. (Damodaran)", obtener)
