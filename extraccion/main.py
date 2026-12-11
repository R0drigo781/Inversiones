r"""
PASO 1 DEL ETL: EXTRACCIÓN
==========================
Punto de entrada: es el único archivo que hay que ejecutar.

Organización:
  main.py          -> ejecuta todas las fuentes en orden
  apoyo.py         -> herramientas comunes (descargas, robots.txt, respaldo, CSV)
  fuentes/
    compartidas.py -> descargas que usan dos carpetas (Damodaran, Banxico y FRED)
    seguras/mx     -> CETES (API de Banxico)
    seguras/usa    -> T-Bills y bonos del Tesoro: rendimiento anual (scraping
                      de Damodaran) y tasa mensual (CSV de FRED)
    apoyo          -> tipo de cambio e inflación (API de Banxico), lista de
                      empresas de los principales índices (scraping de Wikipedia)
                      y euro contra el peso, la libra y el yen (API del BCE)
    generales      -> S&P 500, acciones pequeñas, bonos de empresas, bienes
                      raíces y oro (scraping de Damodaran), tasa mensual de los
                      bonos de empresas (CSV de FRED), bolsas de México,
                      EE.UU., Reino Unido, Alemania, zona euro y Japón (API de
                      la OCDE), y precios de empresas, de bitcoin, del S&P 500
                      con dividendos y del oro (Yahoo Finance con yfinance)

Fuentes mensuales nuevas (26/11/2026, fase M1 del análisis mensual): FRED
(TB3MS, GS10 y BAA) y Yahoo (^SP500TR y GLD) dan por mes lo que Damodaran da
por año. Damodaran se sigue descargando para comparar.

El grupo de apoyo va antes que el de inversiones generales porque Yahoo usa
la lista de empresas que se obtiene de Wikipedia.

Páginas que se ocupan:
  - https://www.banxico.org.mx/SieAPIRest/service/v1/
  - https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/histretSP.html
  - https://en.wikipedia.org (S&P 500, IPC, FTSE 100, DAX, EURO STOXX 50)
  - https://sdmx.oecd.org/public/rest/data/
  - https://data-api.ecb.europa.eu/service/data/EXR/ (Banco Central Europeo)
  - https://fred.stlouisfed.org/graph/fredgraph.csv (FRED: TB3MS, GS10 y BAA)
  - Yahoo Finance, a través de la librería yfinance (empresas, BTC-USD,
    ^SP500TR y GLD)

Citas obligatorias al publicar los datos:
  - "Fuente: Banco de México, https://www.banxico.org.mx"
  - "Fuente: Damodaran, NYU Stern"
  - "Fuente: Wikipedia" (licencia CC BY-SA 4.0)
  - "OCDE (año), Financial market, https://www.oecd.org" (licencia CC BY 4.0)
  - "Fuente: Banco Central Europeo (BCE), https://data.ecb.europa.eu"
  - "FRED, Federal Reserve Bank of St. Louis" (la serie BAA es © Moody's)
  - Yahoo Finance: uso académico autorizado por el docente, sin redistribuir.

Periodo (desde el 25/11/2026): se descarga desde 2000 hasta la fecha de hoy.
La limpieza solo analiza los años completos.

Descarga de solo lo que falta:
  - Banxico, BCE, OCDE, Damodaran, FRED y Wikipedia se bajan completos
    (tardan segundos) y se compara la huella md5 de su CSV con la anterior.
  - Yahoo solo pide las empresas (y bitcoin, el S&P 500 y el oro) a las que
    les falta el último mes completo, y a esas les baja su historial completo
    (ver yahoo_precios.py).
  - Al final se escribe data/registro_descargas.json con lo que pasó en cada
    fuente y si cambió algún archivo de data/crudo/ ("hubo_cambios").

Termina con el código 0 si todas las fuentes tienen datos (nuevos o los
guardados antes) y con 1 si alguna se quedó sin datos. El lanzador del .exe
usa ese código. Excepción (26/11/2026): Damodaran solo sirve para comprobar,
así que si se queda sin datos solo se avisa (SOLO_PARA_COMPROBAR en apoyo.py).
También termina con 1 (30/11/2026) si Yahoo dejó empresas sin ningún precio,
ni nuevo ni guardado ("fuentes_incompletas"): pasa si internet se corta a la
mitad la primera vez. El lanzador reintenta y cada intento pide solo las que
faltan; así el análisis nunca se hace con una parte de las empresas.

Antes de correrlo, desde la carpeta del proyecto:
  1. .venv\Scripts\python -m pip install -r requirements.txt
  2. .venv\Scripts\python extraccion/main.py
"""
import sys

from apoyo import (FECHA_FIN, FECHA_INICIO, SOLO_PARA_COMPROBAR, guardar_registro,
                   huellas_crudo, mostrar_resumen, pagina_de)
from fuentes.apoyo.banxico_apoyo import extraer_banxico_apoyo
from fuentes.apoyo.bce_divisas import extraer_bce
from fuentes.apoyo.wikipedia_empresas import extraer_wikipedia
from fuentes.generales.damodaran_riesgo import extraer_damodaran_riesgo
from fuentes.generales.fred_bonos_empresas import extraer_fred_bonos_empresas
from fuentes.generales.ocde import extraer_ocde
from fuentes.generales.yahoo_bitcoin import extraer_bitcoin
from fuentes.generales.yahoo_indices import extraer_indices
from fuentes.generales.yahoo_precios import extraer_yahoo
from fuentes.seguras.mx.banxico_cetes import extraer_banxico_cetes
from fuentes.seguras.usa.damodaran_bonos import extraer_damodaran_bonos
from fuentes.seguras.usa.fred_tasas import extraer_fred_tasas

# Cambia a False para no consultar Yahoo Finance (empresas, bitcoin, S&P 500 y oro).
ACTIVAR_YAHOO = True


def titulo(texto):
    """Imprime el nombre del grupo de fuentes que se va a descargar."""
    print(f"\n##### {texto} #####")


def main():
    """Ejecuta todas las fuentes en orden; ninguna detiene a las demás.

    Devuelve 0 si todas tienen datos y 1 si alguna se quedó sin datos (salvo las
    que solo sirven para comprobar, como Damodaran: esas solo se avisan) o si Yahoo
    dejó empresas sin ningún precio (fuentes_incompletas, 30/11/2026).
    """
    print("Obteniendo datos de inversiones...")
    print(f"Periodo de descarga: {FECHA_INICIO} a {FECHA_FIN} "
          "(se analizan solo los años completos)")
    huellas_antes = huellas_crudo()

    titulo("Inversiones seguras de México")
    extraer_banxico_cetes()

    titulo("Inversiones seguras de EE.UU.")
    extraer_damodaran_bonos()
    extraer_fred_tasas()

    titulo("Datos de apoyo")
    extraer_banxico_apoyo()
    extraer_wikipedia()
    extraer_bce()

    titulo("Inversiones generales")
    extraer_damodaran_riesgo()
    extraer_fred_bonos_empresas()
    extraer_ocde()
    if ACTIVAR_YAHOO:
        extraer_yahoo()
        extraer_bitcoin()
        extraer_indices()

    mostrar_resumen()
    registro = guardar_registro(huellas_antes)
    if registro["hubo_cambios"]:
        print(f"Archivos que cambiaron: {', '.join(registro['archivos_cambiados'])}")
    else:
        print("Ningún archivo de data/crudo/ cambió: no hay datos nuevos.")
    # Damodaran solo sirve para comprobar (26/11/2026): sin sus datos se sigue, con aviso.
    para_comprobar = [n for n in registro["fuentes_sin_datos"] if n in SOLO_PARA_COMPROBAR]
    necesarias = [n for n in registro["fuentes_sin_datos"] if n not in SOLO_PARA_COMPROBAR]
    if para_comprobar:
        paginas = list(dict.fromkeys(pagina_de(n) for n in para_comprobar))
        print(f"\nAVISO: no respondió {'; '.join(paginas)} y no hay datos guardados. Se sigue "
              "sin ella: solo sirve para comprobar los resultados.")
    if necesarias:
        # Por página (25/11/2026): "Banxico (www.banxico.org.mx)".
        paginas = list(dict.fromkeys(pagina_de(n) for n in necesarias))
        print(f"\nERROR: se quedaron sin datos porque no respondió: {'; '.join(paginas)}. "
              "Revisa la conexión a internet y vuelve a intentarlo.")
    # Sin esas empresas los resultados saldrían incompletos (30/11/2026).
    for nombre in registro["fuentes_incompletas"]:
        faltan = registro["fuentes"][nombre]["empresas_sin_datos"]
        print(f"\nERROR: {pagina_de(nombre)} dejó de responder a la mitad de la descarga y "
              f"faltan los precios de {faltan} empresa{'' if faltan == 1 else 's'}; sin "
              "ellos los resultados saldrían incompletos. Vuelve a intentarlo: solo se "
              "pedirán los que faltan.")
    return 1 if necesarias or registro["fuentes_incompletas"] else 0


if __name__ == "__main__":
    sys.exit(main())
