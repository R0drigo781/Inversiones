"""Limpieza del índice de precios de acciones de la OCDE (data/crudo/generales/oecd_acciones.csv)."""
import pandas as pd

from herramientas import (a_numero, anuales_en_periodo, filas_finales, guardar,
                          leer_crudo, marcar_anios_completos, marcar_nulos,
                          nota, quitar_duplicados, quitar_nulos)

FUENTE = "OCDE"
# Código de país de la OCDE -> clave de la inversión. Reino Unido, Alemania, zona euro y
# Japón se agregaron el 23/11/2026 en lugar de las canastas de empresas (sesgo de
# supervivencia). Un país que no esté aquí se descarta.
CLAVES = {"MEX": "bolsa_mexico", "USA": "bolsa_usa", "GBR": "bolsa_reino_unido",
          "DEU": "bolsa_alemania", "EA20": "bolsa_zona_euro", "JPN": "bolsa_japon"}


def limpiar_ocde():
    """Deja solo país, mes e índice, y calcula cuánto subió la bolsa cada año.

    Guarda data/limpio/generales/bolsa_mensual.csv. El rendimiento anual compara el
    índice de diciembre contra el de diciembre del año anterior.
    Devuelve (rendimientos anuales, precios mensuales con clave y fecha).
    """
    df = leer_crudo("oecd_acciones", FUENTE, ["REF_AREA", "TIME_PERIOD", "OBS_VALUE"])
    print(f"   Se descartaron {len(df.columns) - 3} columnas descriptivas de la OCDE.")
    df = df.rename(columns={"REF_AREA": "pais", "TIME_PERIOD": "mes",
                            "OBS_VALUE": "texto"})[["pais", "mes", "texto"]]
    df = marcar_nulos(df, ["pais", "mes", "texto"])
    df = quitar_duplicados(df, ["pais", "mes"], FUENTE, "bolsa")
    df["indice"] = a_numero(df["texto"], "índices de la bolsa", FUENTE)
    df = quitar_nulos(df, ["pais", "mes", "indice"], FUENTE, "bolsa")
    mensual = df.drop(columns="texto").sort_values(["pais", "mes"]).reset_index(drop=True)
    guardar(mensual, "bolsa_mensual", FUENTE)
    filas_finales(FUENTE, len(mensual))

    precios = pd.DataFrame({
        "clave": mensual["pais"].map(CLAVES),
        "fecha": pd.to_datetime(mensual["mes"] + "-01", format="%Y-%m-%d"),
        "precio": mensual["indice"],
    }).dropna(subset=["clave"])
    precios = marcar_anios_completos(precios)
    anual = anuales_en_periodo(precios, FUENTE)
    nota(FUENTE, "Es un índice de precio SIN dividendos, en la moneda de cada país "
                 "(pesos, dólares, libras, euros o yenes). Por eso la de EE.UU. gana "
                 "menos que el S&P 500 de Damodaran, que sí incluye dividendos.")
    nota(FUENTE, "Se usan estos índices oficiales y no 'canastas' armadas con las "
                 "empresas actuales de cada índice: el índice oficial sí incluye a "
                 "las empresas que en su momento formaban parte de él y después "
                 "quebraron o salieron, así que no tiene sesgo de supervivencia.")
    nota(FUENTE, "Rendimiento anual = índice de diciembre contra diciembre del año anterior.")
    return anual, precios
