"""
Limpieza de los datos de Yahoo Finance: precios de empresas, bitcoin y, desde el
26/11/2026 (análisis mensual), el S&P 500 con dividendos (^SP500TR) y el oro (GLD).
Los tipos de cambio del euro, la libra y el yen vienen del BCE (limpiadores/bce.py).

Para todos se usa la misma regla: rendimiento anual = precio ajustado de
diciembre contra diciembre del año anterior, solo en años con sus 12 meses.

Antes de calcular los rendimientos de las empresas se corrigen los errores
de escala de Yahoo (ver limpiadores/saltos_precio.py).
"""
import re

import pandas as pd

from herramientas import (a_numero, anuales_en_periodo,
                          corregido, excluir, filas_finales, guardar,
                          leer_crudo, marcar_anios_completos, marcar_nulos,
                          nota, quitar_duplicados, quitar_nulos, ruta_crudo,
                          sospechoso)
from limpiadores.saltos_precio import corregir_saltos

FUENTE_EMPRESAS = "Yahoo: empresas"
FUENTE_BITCOIN = "Yahoo: bitcoin"
FUENTE_INDICES = "Yahoo: S&P 500 y oro"
# Ticker de Yahoo -> clave de la inversión (las mismas claves que se usaban con Damodaran).
INDICES = {"^SP500TR": "sp500", "GLD": "oro"}

# Moneda según el sufijo del ticker de Yahoo (la bolsa donde cotiza).
MONEDA_POR_SUFIJO = {
    "": "USD",    # EE.UU.
    "MX": "MXN",  # Bolsa Mexicana
    "L": "GBP",   # Londres (Yahoo da el precio en peniques; ver saltos_precio.py)
    "DE": "EUR",  # Xetra, Alemania
    "PA": "EUR",  # Euronext París
    "AS": "EUR",  # Euronext Ámsterdam
    "MI": "EUR",  # Borsa Italiana, Milán
    "MC": "EUR",  # Bolsa de Madrid
    "BR": "EUR",  # Euronext Bruselas
    "HE": "EUR",  # Nasdaq Helsinki (Finlandia usa el euro)
    "T": "JPY",   # Tokio
}
# Límites para señalar rendimientos anuales raros (no se borran).
LIMITE_ALTO = 300
LIMITE_BAJO = -100


def moneda_de(ticker):
    """Devuelve la moneda de un ticker según su sufijo, o None si no se conoce."""
    sufijo = re.search(r"\.([A-Z]+)$", ticker)
    return MONEDA_POR_SUFIJO.get(sufijo.group(1) if sufijo else "")


def limpiar_mensual(nombre_raw, fuente, descripcion):
    """Limpia un CSV mensual de Yahoo: nulos, duplicados, fechas y números.

    Devuelve columnas clave, fecha, precio, volumen, anio y anio_completo.
    """
    columnas = ["ticker", "fecha", "precio_ajustado", "volumen"]
    df = leer_crudo(nombre_raw, fuente, columnas)
    df = marcar_nulos(df, columnas)
    df = quitar_duplicados(df, ["ticker", "fecha"], fuente, descripcion)
    df["fecha"] = pd.to_datetime(df["fecha"], format="%Y-%m-%d", errors="coerce")
    df["precio"] = a_numero(df["precio_ajustado"], f"precios de {descripcion}", fuente)
    df["volumen"] = a_numero(df["volumen"], f"volumen de {descripcion}", fuente)
    df = quitar_nulos(df, ["ticker", "fecha", "precio"], fuente, descripcion)

    no_positivo = df["precio"] <= 0
    excluir(fuente, "precios ajustados en cero o negativos, un error del ajuste por "
                    "dividendos de Yahoo en años antiguos (ticker y mes)",
            df.loc[no_positivo, "ticker"] + " " + df.loc[no_positivo, "fecha"].dt.strftime("%Y-%m"))
    df = df[~no_positivo]

    df = df.rename(columns={"ticker": "clave"})[["clave", "fecha", "precio", "volumen"]]
    return marcar_anios_completos(df.sort_values(["clave", "fecha"]).reset_index(drop=True))


def senalar_sospechosos(anual, fuente):
    """Anota los rendimientos de más de 300% o menos de -100% en un año."""
    raros = anual[(anual["rendimiento_pct"] > LIMITE_ALTO) | (anual["rendimiento_pct"] < LIMITE_BAJO)]
    for fila in raros.itertuples():
        sospechoso(fuente, f"{fila.clave} en {fila.anio}: {fila.rendimiento_pct:.1f}%")
    if not raros.empty:
        print(f"   {len(raros)} rendimientos sospechosos señalados (no se borraron).")


def corregir_escala(mensual):
    """Corrige los saltos de escala (peniques/libras y divisiones de acciones).

    Usa limpiadores/saltos_precio.py, guarda el detalle mes por mes en
    data/limpio/generales/correcciones_precios.csv y lo anota en el reporte.
    Devuelve (precios corregidos, meses recortados, años no confiables).
    """
    columnas = mensual.columns
    nuevo, detalle, recortes, anios_malos, resumen = corregir_saltos(mensual)
    nuevo = marcar_anios_completos(nuevo[["clave", "fecha", "precio", "volumen", "moneda"]])
    nuevo = nuevo[columnas].sort_values(["clave", "fecha"]).reset_index(drop=True)

    excluir(FUENTE_EMPRESAS, "meses anteriores a un cambio de escala de 8 veces o más que "
                             "nunca regresa; no se sabe qué tramo está bien y se usa el más "
                             "reciente (clave y mes)", recortes)
    corregido(FUENTE_EMPRESAS, resumen)
    if not detalle.empty:
        guardar(detalle, "correcciones_precios", FUENTE_EMPRESAS)
    print(f"   Errores de escala: {len(detalle)} meses corregidos y {len(recortes)} "
          f"recortados en {len(resumen)} empresas.")
    nota(FUENTE_EMPRESAS, "Errores de escala de Yahoo: algunos meses venían en libras en vez de "
                          "peniques (×100) o con una división de acciones sin ajustar (×4, ×5, "
                          "×10). Se detectan porque el precio salta y luego regresa a su nivel; "
                          "las caídas reales (por ejemplo AIG en 2008) no regresan así y no se "
                          "tocaron. Ver la tabla de errores corregidos.")
    return nuevo, recortes, anios_malos


def limpiar_empresas(catalogo):
    """Precios mensuales de las empresas: limpieza y rendimiento anual en su moneda.

    Devuelve (rendimientos anuales con moneda, precios mensuales con moneda,
    tickers sin datos en Yahoo).
    """
    mensual = limpiar_mensual("yahoo_precios_mensuales", FUENTE_EMPRESAS, "precios de empresas")

    fuera = ~mensual["clave"].isin(catalogo["ticker"])
    excluir(FUENTE_EMPRESAS, "tickers que no están en el catálogo de Wikipedia",
            sorted(set(mensual.loc[fuera, "clave"])))
    mensual = mensual[~fuera].copy()

    mensual["moneda"] = mensual["clave"].map(moneda_de)
    sin_moneda = mensual["moneda"].isna()
    excluir(FUENTE_EMPRESAS, "tickers con sufijo de bolsa desconocido",
            sorted(set(mensual.loc[sin_moneda, "clave"])))
    mensual = mensual[~sin_moneda]
    nota(FUENTE_EMPRESAS, "Moneda según la bolsa: sin sufijo = USD, .MX = MXN, .L = GBP "
                          "(en peniques), .DE .PA .AS .MI .MC .BR .HE = EUR, "
                          ".T = JPY (bolsa de Tokio, Nikkei 225).")

    mensual, recortes, anios_malos = corregir_escala(mensual)

    ruta_fallidos = ruta_crudo("yahoo_fallidos")
    fallidos = (pd.read_csv(ruta_fallidos, dtype=str, encoding="utf-8-sig")["ticker"].dropna().tolist()
                if ruta_fallidos.exists() else [])
    excluir(FUENTE_EMPRESAS, "empresas para las que Yahoo no regresó datos", fallidos)

    anual = anuales_en_periodo(mensual, FUENTE_EMPRESAS)
    no_confiable = pd.Series(list(zip(anual["clave"], anual["anio"]))).isin(anios_malos).to_numpy()
    excluir(FUENTE_EMPRESAS, "años cuyo precio de diciembre (de ese año o del anterior) "
                             "seguía sin cuadrar después de corregir la escala; no se "
                             "inventó un precio (clave y año)",
            [f"{c} {a}" for c, a in anual.loc[no_confiable, ["clave", "anio"]].to_numpy()])
    anual = anual[~no_confiable].reset_index(drop=True)
    anual["moneda"] = anual["clave"].map(moneda_de)
    nota(FUENTE_EMPRESAS, "Yahoo se descargó desde diciembre de 2000, así que las empresas "
                          "que ya cotizaban tienen rendimiento de 2001 (diciembre de 2001 "
                          "contra diciembre de 2000).")
    senalar_sospechosos(anual, FUENTE_EMPRESAS)
    filas_finales(FUENTE_EMPRESAS, len(mensual))
    return anual, mensual, fallidos


def limpiar_bitcoin():
    """Precios mensuales de bitcoin: limpieza y rendimiento anual en dólares."""
    mensual = limpiar_mensual("yahoo_bitcoin", FUENTE_BITCOIN, "precios de bitcoin")
    mensual["clave"] = "bitcoin"
    mensual["moneda"] = "USD"
    anual = anuales_en_periodo(mensual, FUENTE_BITCOIN)
    anual["moneda"] = "USD"
    nota(FUENTE_BITCOIN, "Yahoo tiene bitcoin desde septiembre de 2014, así que 2014 queda "
                         "incompleto y el primer año con rendimiento es 2015. No se "
                         "rellenaron los años anteriores.")
    senalar_sospechosos(anual, FUENTE_BITCOIN)
    filas_finales(FUENTE_BITCOIN, len(mensual))
    return anual, mensual


def limpiar_indices():
    """Precios mensuales del S&P 500 con dividendos y del oro: limpieza y rendimiento anual.

    Desde el 26/11/2026 reemplazan a los datos anuales de Damodaran, que ahora solo
    sirven para comprobar. Devuelve (rendimientos anuales, precios mensuales).
    """
    mensual = limpiar_mensual("yahoo_indices", FUENTE_INDICES, "S&P 500 y oro")
    desconocidos = ~mensual["clave"].isin(INDICES)
    excluir(FUENTE_INDICES, "tickers que no se usan", sorted(set(mensual.loc[desconocidos, "clave"])))
    mensual = mensual[~desconocidos].copy()
    mensual["clave"] = mensual["clave"].map(INDICES)
    mensual["moneda"] = "USD"
    anual = anuales_en_periodo(mensual, FUENTE_INDICES)
    anual["moneda"] = "USD"
    nota(FUENTE_INDICES, "S&P 500: el índice ^SP500TR de Yahoo, que suma los dividendos "
                         "reinvertidos (como el de Damodaran). Oro: el fondo GLD, que guarda "
                         "oro físico; existe desde noviembre de 2004, así que el oro empieza "
                         "en 2005.")
    nota(FUENTE_INDICES, "Precios en dólares, ajustados, del cierre de cada mes. Rendimiento "
                         "anual = diciembre contra diciembre anterior (lo mismo que juntar sus "
                         "12 meses).")
    senalar_sospechosos(anual, FUENTE_INDICES)
    filas_finales(FUENTE_INDICES, len(mensual))
    return anual, mensual
