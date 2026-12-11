"""Limpieza de la lista de empresas de Wikipedia (data/crudo/apoyo/wikipedia_empresas.csv)."""
from herramientas import (excluir, filas_finales, leer_crudo, marcar_nulos,
                          nota, quitar_duplicados)

FUENTE = "Wikipedia"

# Cada índice usa su propia clasificación (GICS en S&P 500, IPC y EURO STOXX
# 50, ICB en FTSE 100, Prime Standard en DAX y los 36 sectores de la bolsa de
# Tokio en el Nikkei 225). Se llevan a 11 sectores comunes en español, basados
# en los de GICS.
SECTORES = {
    # GICS y variantes
    "communication services": "Comunicaciones", "communication": "Comunicaciones",
    "telecommunication services": "Comunicaciones", "telecommunication": "Comunicaciones",
    "consumer discretionary": "Consumo discrecional",
    "consumer staples": "Consumo básico",
    "energy": "Energía",
    "financials": "Finanzas", "financial": "Finanzas",
    "health care": "Salud", "healthcare": "Salud",
    "industrials": "Industria",
    "information technology": "Tecnología", "technology": "Tecnología",
    "materials": "Materiales",
    "real estate": "Bienes raíces",
    "utilities": "Servicios públicos",
    # DAX (Prime Standard)
    "aerospace & defence": "Industria", "apparel": "Consumo discrecional",
    "automotive": "Consumo discrecional", "biotech": "Salud",
    "chemicals": "Materiales", "construction materials": "Materiales",
    "consumer goods": "Consumo básico", "distribution": "Industria",
    "e-commerce": "Consumo discrecional", "energy technology": "Industria",
    "financial services": "Finanzas", "insurance": "Finanzas",
    "logistics": "Industria", "mechanical engineering": "Industria",
    "medical equipment": "Salud", "pharmaceuticals": "Salud",
    # FTSE 100 (ICB)
    "aerospace and defense": "Industria", "banks": "Finanzas",
    "beverages": "Consumo básico", "closed end investments": "Finanzas",
    "construction and materials": "Industria",
    "consumer services": "Consumo discrecional", "electricity": "Servicios públicos",
    "electronic and electrical equipment": "Industria",
    "finance and credit services": "Finanzas", "food producers": "Consumo básico",
    "gas, water and multi-utilities": "Servicios públicos",
    "general industrials": "Industria",
    "household goods and home construction": "Consumo discrecional",
    "industrial engineering": "Industria",
    "industrial metals and mining": "Materiales",
    "industrial support services": "Industria",
    "investment banking and brokerage services": "Finanzas",
    "leisure goods": "Consumo discrecional", "life insurance": "Finanzas",
    "media": "Comunicaciones", "medical equipment and services": "Salud",
    "non-renewable energy": "Energía", "non-life insurance": "Finanzas",
    "personal care, drug and grocery stores": "Consumo básico",
    "personal goods": "Consumo discrecional",
    "pharmaceuticals, biotechnology and marijuana producers": "Salud",
    "precious metals and mining": "Materiales",
    "real estate investment trusts": "Bienes raíces",
    "retailers": "Consumo discrecional",
    "software and computer services": "Tecnología",
    "telecommunications service providers": "Comunicaciones",
    "tobacco": "Consumo básico", "travel and leisure": "Consumo discrecional",
    # Nikkei 225 (sectores de la bolsa de Tokio). Ya cubiertos arriba: automotive,
    # chemicals, insurance, pharmaceuticals y real estate. Cuando un sector junta
    # empresas de varios tipos se elige el que tiene la mayoría (ver comentarios).
    "air transport": "Industria", "banking": "Finanzas",
    "communications": "Comunicaciones",
    "construction": "Industria",
    "electric machinery": "Tecnología",  # Sony, Tokyo Electron, Keyence, Hitachi...
    "electric power": "Servicios públicos", "fishery": "Consumo básico",
    "foods": "Consumo básico", "gas": "Servicios públicos",
    "glass & ceramics": "Materiales", "land transport": "Industria",
    "machinery": "Industria", "marine transport": "Industria",
    "mining": "Energía",  # solo Inpex, que extrae petróleo y gas
    "nonferrous metals": "Materiales",
    "other financial services": "Finanzas",
    "other manufacturing": "Consumo discrecional",  # Bandai Namco, Yamaha, imprentas
    "petroleum": "Energía",
    "precision instruments": "Tecnología",  # Disco, Nikon, Konica; también Olympus y Terumo
    "pulp & paper": "Materiales", "railway/bus": "Industria",
    "retail": "Consumo discrecional",
    "rubber": "Consumo discrecional",  # llantas: Bridgestone, Yokohama
    "securities": "Finanzas",
    "services": "Comunicaciones",  # mayoría de medios y videojuegos: Nintendo, Dentsu, Konami
    "shipbuilding": "Industria", "steel": "Materiales",
    "textiles & apparel": "Materiales",  # fibras sintéticas: Toray, Teijin
    "trading companies": "Industria",
}
PAISES = {"Germany": "Alemania", "France": "Francia", "Netherlands": "Países Bajos",
          "Italy": "Italia", "Spain": "España", "Belgium": "Bélgica",
          "Finland": "Finlandia"}
# Cuando una empresa está en varios índices, se toman nombre, sector y país del
# primero de esta lista (EURO STOXX 50 antes que DAX porque trae el país de la
# sede y sectores GICS).
PRIORIDAD = ["S&P 500", "EURO STOXX 50", "S&P/BMV IPC", "FTSE 100", "DAX", "Nikkei 225"]


def limpiar_wikipedia():
    """Deja una fila por empresa, con sector común en español y sus índices juntos.

    Devuelve el catálogo con: ticker, nombre, pais, sector, sector_original,
    indices. El archivo empresas.csv se guarda al unir, cuando ya se sabe la
    moneda y los años disponibles de cada empresa.
    """
    columnas = ["indice", "nombre", "ticker_original", "ticker_yahoo", "sector", "pais"]
    df = leer_crudo("wikipedia_empresas", FUENTE, columnas)
    df = marcar_nulos(df, columnas)
    df = quitar_duplicados(df, ["indice", "ticker_original"], FUENTE, "empresas por índice")

    sin_ticker = df["ticker_yahoo"].isna()
    excluir(FUENTE, "empresas sin ticker de Yahoo",
            df.loc[sin_ticker, "indice"] + ": " + df.loc[sin_ticker, "ticker_original"])
    df = df[~sin_ticker].copy()

    df["sector_original"] = df["sector"]
    df["sector"] = df["sector"].str.strip().str.lower().map(SECTORES)
    sin_sector = df["sector"].isna()
    if sin_sector.any():
        nota(FUENTE, "Sectores sin equivalencia, quedaron como \"Sin clasificar\": "
                     f"{sorted(set(df.loc[sin_sector, 'sector_original'].fillna('(vacío)')))}")
    df["sector"] = df["sector"].fillna("Sin clasificar")
    df["pais"] = df["pais"].replace(PAISES)

    df["prioridad"] = df["indice"].map({i: n for n, i in enumerate(PRIORIDAD)}).fillna(99)
    df = df.sort_values(["ticker_yahoo", "prioridad"])
    indices = df.groupby("ticker_yahoo")["indice"].agg(
        lambda s: ", ".join(sorted(set(s), key=PRIORIDAD.index)))
    catalogo = (df.groupby("ticker_yahoo")
                [["nombre", "pais", "sector", "sector_original"]].first()
                .join(indices.rename("indices"))
                .rename_axis("ticker").reset_index())

    juntadas = len(df) - len(catalogo)
    print(f"   {len(df)} filas -> {len(catalogo)} empresas "
          f"({juntadas} filas eran empresas repetidas en otro índice).")
    nota(FUENTE, f"Se juntaron {juntadas} filas de empresas que están en dos índices "
                 "(DAX y EURO STOXX 50): quedan una sola vez, con ambos índices en la "
                 "columna \"indices\".")
    nota(FUENTE, "Los sectores de cada índice se unificaron en 11 sectores en español "
                 "(Tecnología, Salud, Finanzas, Consumo discrecional, Consumo básico, "
                 "Industria, Energía, Materiales, Servicios públicos, Bienes raíces y "
                 "Comunicaciones).")
    nota(FUENTE, "Nikkei 225: Wikipedia lo clasifica con los sectores de la bolsa de Tokio, "
                 "que son más detallados. Cada uno se asignó al sector común más parecido. "
                 "En los que mezclan empresas de varios tipos se eligió el de la mayoría, "
                 "por ejemplo \"Services\" -> Comunicaciones (Nintendo, Dentsu, Konami) y "
                 "\"Precision instruments\" -> Tecnología (Disco, Nikon), aunque Olympus y "
                 "Terumo son de salud. Es una aproximación por sector, no empresa por empresa.")
    filas_finales(FUENTE, len(catalogo))
    return catalogo
