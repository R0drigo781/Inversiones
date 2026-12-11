"""Scraping de Damodaran: inversiones con riesgo de EE.UU.

Fuente: Damodaran, NYU Stern,
https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/histretSP.html
"""
from apoyo import procesar_fuente
from fuentes.compartidas import columnas_damodaran, mostrar_anios, tabla_damodaran

# Palabras con las que se reconocen las columnas en los títulos de la tabla.
INVERSIONES = ["S&P 500", "Small cap", "Baa", "Real Estate", "Gold"]


def extraer_damodaran_riesgo():
    """Scraping: S&P 500, acciones pequeñas, bonos de empresas, bienes raíces y oro.

    Usa la misma descarga que damodaran_bonos.py. Guarda el año y, por cada
    inversión, su rendimiento anual y su valor acumulado de $100, con las dos
    filas de títulos de la tabla original. Los rendimientos vienen en dólares.
    """
    def obtener():
        """Toma de la tabla de Damodaran las columnas de INVERSIONES (la página se baja una vez)."""
        df = columnas_damodaran(tabla_damodaran(), INVERSIONES)
        mostrar_anios(df)
        return df

    return procesar_fuente("damodaran_riesgo",
                           "inversiones con riesgo de EE.UU. (Damodaran)",
                           obtener)
