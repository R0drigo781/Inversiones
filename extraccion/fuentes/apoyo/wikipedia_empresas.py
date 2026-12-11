"""
Scraping de Wikipedia: empresas que forman los principales índices bursátiles.

Sirve de apoyo para saber qué empresas consultar en Yahoo Finance.
Fuente: Wikipedia, https://en.wikipedia.org .

Columnas del CSV (data/crudo/apoyo/wikipedia_empresas.csv):
  indice, nombre, ticker_original, ticker_yahoo, sector, pais,
  en_varios_indices, otros_indices
El país es el de la sede cuando la tabla lo trae (EURO STOXX 50); en los demás
índices es el país del índice.

El Nikkei 225 no tiene tabla: sus empresas vienen en listas por sector, como
"Toyota Motor Corp. ( TYO : 7203 )". Se leen con leer_nikkei(). El código de
la bolsa de Tokio se guarda siempre como texto: son 4 caracteres y desde 2024
algunos llevan letra (Kioxia = 285A), así que convertirlo a número lo rompería.
"""
import re

import pandas as pd

from bs4 import BeautifulSoup

from apoyo import (FuenteNoDisponible, anotar, descargar, explicar_error, leer_tabla_html,
                   procesar_fuente, revisar_robots, ruta_crudo)

# ----------------------------------------------------------------------
# Configuración: cambia True/False para elegir qué índices se descargan.
# ----------------------------------------------------------------------
INDICES_ACTIVOS = {
    "S&P 500": True,
    "S&P/BMV IPC": True,
    "FTSE 100": True,
    "DAX": True,
    "EURO STOXX 50": True,
    "Nikkei 225": True,
}


# ----------------------------------------------------------------------
# Conversión de claves al formato de Yahoo. Si una clave no tiene el formato
# esperado se devuelve "" para no inventar un ticker.
# ----------------------------------------------------------------------
def convertir_eeuu(clave):
    """S&P 500: "BRK.B" -> "BRK-B". Solo letras, con clase opcional."""
    yahoo = clave.replace(".", "-")
    return yahoo if re.fullmatch(r"[A-Z]+(-[A-Z])?", yahoo) else ""


def convertir_mexico(clave):
    """IPC: clave y serie juntas, sin espacios ni "*", más ".MX".

    "ALFA A" -> "ALFAA.MX", "CEMEX CPO" -> "CEMEXCPO.MX", "PE&OLES" -> "PE&OLES.MX".
    """
    yahoo = clave.replace(" ", "").replace("*", "")
    return f"{yahoo}.MX" if re.fullmatch(r"[A-Z0-9&\-]+", yahoo) else ""


def convertir_londres(clave):
    """FTSE 100: "BT.A" -> "BT-A.L", "RR." -> "RR.L"."""
    yahoo = clave.rstrip(".").replace(".", "-")
    return f"{yahoo}.L" if re.fullmatch(r"[A-Z0-9]+(-[A-Z])?", yahoo) else ""


# Sufijos de Yahoo de las bolsas europeas que aparecen en el DAX y el EURO STOXX 50.
SUFIJOS_EUROPA = {"DE": "Xetra (Alemania)", "PA": "París", "AS": "Ámsterdam",
                  "MI": "Milán", "MC": "Madrid", "BR": "Bruselas",
                  "HE": "Helsinki"}


def convertir_europa(clave):
    """DAX y EURO STOXX 50: Wikipedia ya usa el formato de Yahoo ("ADS.DE").

    Se acepta tal cual si el sufijo es de una bolsa conocida.
    """
    coincide = re.fullmatch(r"[A-Z0-9\-]+\.([A-Z]{1,2})", clave)
    return clave if coincide and coincide.group(1) in SUFIJOS_EUROPA else ""


def convertir_tokio(clave):
    """Nikkei 225: código de la bolsa de Tokio más ".T". "7203" -> "7203.T".

    Son 4 números o letras ("285A" -> "285A.T"); se trata siempre como texto.
    """
    return f"{clave}.T" if re.fullmatch(r"[0-9][0-9A-Z]{3}", clave) else ""


# Cómo leer cada página: texto que identifica la tabla, títulos de las
# columnas que se guardan, país del índice y conversión de claves.
INDICES = {
    "S&P 500": {
        "url": "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
        "texto_tabla": "GICS Sector",
        "columnas": {"nombre": "Security", "ticker": "Symbol", "sector": "GICS Sector"},
        "pais": "Estados Unidos",
        "convertir": convertir_eeuu,
    },
    "S&P/BMV IPC": {
        "url": "https://en.wikipedia.org/wiki/Indice_de_Precios_y_Cotizaciones",
        "texto_tabla": "Sub-Industry",
        "columnas": {"nombre": "Name", "ticker": "Symbol", "sector": "Sector"},
        "pais": "México",
        "convertir": convertir_mexico,
    },
    "FTSE 100": {
        "url": "https://en.wikipedia.org/wiki/FTSE_100_Index",
        "texto_tabla": "ISIN",
        "columnas": {"nombre": "Company", "ticker": "Ticker",
                     "sector": "industry classification"},
        "pais": "Reino Unido",
        "convertir": convertir_londres,
    },
    "DAX": {
        "url": "https://en.wikipedia.org/wiki/DAX",
        "texto_tabla": "Prime Standard Sector",
        "columnas": {"nombre": "Company", "ticker": "Ticker",
                     "sector": "Prime Standard Sector"},
        "pais": "Alemania",
        "convertir": convertir_europa,
    },
    "EURO STOXX 50": {
        "url": "https://en.wikipedia.org/wiki/EURO_STOXX_50",
        "texto_tabla": "Registered office",
        "columnas": {"nombre": "Name", "ticker": "Ticker", "sector": "Sector",
                     "pais": "Registered office"},
        "pais": None,  # viene en la tabla
        "convertir": convertir_europa,
    },
    "Nikkei 225": {
        "url": "https://en.wikipedia.org/wiki/Nikkei_225",
        "pais": "Japón",
        "convertir": convertir_tokio,
        "leer": "lista",  # no tiene tabla; ver leer_nikkei()
        "minimo": 200,    # si salen menos, la página cambió
    },
}
# "Toyota Motor Corp. ( TYO : 7203 )": nombre antes del paréntesis y código.
PATRON_NIKKEI = re.compile(r"^(?P<nombre>.+?)\s*\(\s*(?:TYO|TSE)\s*:\s*(?P<codigo>[0-9A-Z]{4})\s*\)")
COLUMNAS_BASE = ["indice", "nombre", "ticker_original", "ticker_yahoo", "sector", "pais"]


def buscar_columna(encabezados, texto):
    """Devuelve la posición de la columna con ese título (exacto o que lo contenga)."""
    texto = texto.lower()
    for exacto in (True, False):
        for posicion, titulo in enumerate(encabezados):
            titulo = titulo.lower()
            if (titulo == texto) if exacto else (texto in titulo):
                return posicion
    raise FuenteNoDisponible(f"La tabla ya no tiene la columna '{texto}'.")


def leer_nikkei(html):
    """Lee las empresas del Nikkei 225 de las listas de la sección "Components".

    Cada subtítulo (h3) es un sector y cada elemento de la lista es una
    empresa. Devuelve un DataFrame con nombre, ticker_original y sector, todo
    como texto.
    """
    sopa = BeautifulSoup(html, "lxml")
    titulo = sopa.find(lambda e: e.name == "h2" and e.get_text(strip=True) == "Components")
    if titulo is None:
        raise FuenteNoDisponible("La página ya no tiene la sección 'Components'.")
    # En Wikipedia el h2 viene dentro de un div; se recorre desde ahí hasta el siguiente h2.
    inicio = titulo.find_parent("div", class_="mw-heading") or titulo
    filas, sector = [], None
    for elemento in inicio.find_all_next(["h2", "h3", "li"]):
        if elemento.name == "h2" and elemento is not titulo:
            break
        if elemento.name == "h3":
            sector = elemento.get_text(" ", strip=True)
        elif elemento.name == "li" and sector:
            texto = " ".join(elemento.get_text(" ").split())
            texto = re.sub(r"\s+([,.])", r"\1", texto)  # "Hitachi , Ltd." -> "Hitachi, Ltd."
            coincide = PATRON_NIKKEI.match(texto)
            if coincide:
                filas.append({"nombre": coincide["nombre"], "ticker_original": coincide["codigo"],
                              "sector": sector})
    return pd.DataFrame(filas, columns=["nombre", "ticker_original", "sector"], dtype=str)


def leer_indice(nombre_indice, config):
    """Descarga la página de un índice y devuelve sus empresas."""
    revisar_robots(config["url"])
    if config.get("leer") == "lista":
        empresas = leer_nikkei(descargar("GET", config["url"]).text)
        if len(empresas) < config["minimo"]:
            raise FuenteNoDisponible(f"Solo se encontraron {len(empresas)} empresas; "
                                     "la página pudo haber cambiado.")
        empresas.insert(0, "indice", nombre_indice)
        empresas["pais"] = config["pais"]
        empresas["ticker_yahoo"] = empresas["ticker_original"].map(config["convertir"])
        return empresas[COLUMNAS_BASE]
    df = leer_tabla_html(descargar("GET", config["url"]).text, config["texto_tabla"])
    # Títulos sin las notas de referencia, como "ISIN [ 34 ]".
    encabezados = [re.sub(r"\[\s*\d+\s*\]", "", t).strip() for t in df.iloc[0]]
    posiciones = {campo: buscar_columna(encabezados, texto)
                  for campo, texto in config["columnas"].items()}
    datos = df.iloc[1:]
    empresas = pd.DataFrame({
        "indice": nombre_indice,
        "nombre": datos[posiciones["nombre"]].to_numpy(),
        "ticker_original": datos[posiciones["ticker"]].to_numpy(),
        "sector": datos[posiciones["sector"]].to_numpy(),
        "pais": (datos[posiciones["pais"]].to_numpy() if "pais" in posiciones
                 else config["pais"]),
    })
    empresas = empresas[empresas["ticker_original"].str.strip() != ""]
    empresas["ticker_yahoo"] = empresas["ticker_original"].map(config["convertir"])
    return empresas[COLUMNAS_BASE]


def marcar_repetidas(df):
    """Marca las empresas que están en más de un índice, sin borrar ninguna.

    Se reconocen por su ticker de Yahoo. Las que no tienen ticker de Yahoo se
    tratan como únicas. Regresa una tabla nueva con las columnas en_varios_indices y
    otros_indices; la que recibe no cambia (28/11/2026).
    """
    clave = df["ticker_yahoo"].where(df["ticker_yahoo"] != "",
                                     df["indice"] + "|" + df["ticker_original"])
    indices_por_clave = df.groupby(clave)["indice"].agg(list)
    otros = [", ".join(indice for indice in indices_por_clave[c] if indice != propio)
             for c, propio in zip(clave, df["indice"])]
    return df.assign(en_varios_indices=clave.map(indices_por_clave.str.len()) > 1,
                     otros_indices=otros)


def leer_previo():
    """Lee el último CSV guardado para usarlo como respaldo de un índice que falle."""
    ruta = ruta_crudo("wikipedia_empresas")
    if not ruta.exists():
        return None
    return pd.read_csv(ruta, dtype=str, keep_default_na=False,
                       encoding="utf-8-sig")[COLUMNAS_BASE]


def extraer_wikipedia():
    """Scraping: empresas de los índices activos en INDICES_ACTIVOS.

    Si un índice falla se usan sus datos guardados anteriormente; si no hay,
    se omite y se avisa. Las claves que no se pudieron convertir al formato
    de Yahoo se listan en consola.
    """
    def obtener():
        """Lee las empresas de cada índice activo y las junta en una sola tabla.

        Si un índice no responde, usa lo guardado de ese índice y lo anota como respaldo
        parcial; si tampoco hay datos guardados, lo omite. Sin ningún índice, lanza
        FuenteNoDisponible.
        """
        previo = leer_previo()
        partes = []
        con_respaldo = []  # índices que usaron sus datos guardados (para el registro, 25/11/2026)
        for nombre, activo in INDICES_ACTIVOS.items():
            if not activo:
                continue
            try:
                empresas = leer_indice(nombre, INDICES[nombre])
                sin_convertir = (empresas["ticker_yahoo"] == "").sum()
                print(f"   {nombre}: {len(empresas)} empresas, "
                      f"{sin_convertir} claves sin convertir.")
            except Exception as error:
                print(f"   {nombre}: problema: {explicar_error(error)}")
                empresas = (previo[previo["indice"] == nombre]
                            if previo is not None else pd.DataFrame())
                if empresas.empty:
                    print("   Se omite este índice.")
                    con_respaldo.append(f"{nombre} (omitido, sin datos guardados)")
                    continue
                print(f"   Se usaron los datos guardados anteriormente "
                      f"({len(empresas)} empresas).")
                con_respaldo.append(nombre)
            partes.append(empresas)
        if not partes:
            raise FuenteNoDisponible("No se pudo obtener ningún índice.")
        if con_respaldo:
            anotar("wikipedia_empresas", respaldo_parcial=con_respaldo)

        df = marcar_repetidas(pd.concat(partes, ignore_index=True))
        repetidas = df[df["en_varios_indices"]]["ticker_yahoo"].nunique()
        print(f"   Total: {len(df)} filas, {df['ticker_yahoo'].replace('', pd.NA).nunique()} "
              f"tickers de Yahoo distintos, {repetidas} empresas en varios índices.")
        sin = df[df["ticker_yahoo"] == ""]
        if not sin.empty:
            print("   Claves sin convertir: "
                  + ", ".join(f"{i}: {t}" for i, t in zip(sin["indice"], sin["ticker_original"])))
        return df

    return procesar_fuente("wikipedia_empresas",
                           "empresas de los principales índices (Wikipedia)",
                           obtener)
