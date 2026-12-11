"""
Limpieza de las tasas mensuales de FRED (desde el 26/11/2026, fase M2 del análisis mensual).

Lee data/crudo/seguras/fred_tasas_seguras.csv (TB3MS y GS10) y
data/crudo/generales/fred_bonos_empresas.csv (BAA): la tasa de interés anual
promedio de cada mes, en %. Con ella se ESTIMA el rendimiento de cada mes, porque
FRED publica tasas, no precios de un bono:

  - T-Bill a 3 meses (TB3MS): rendimiento del mes = tasa ÷ 12.
    Ejemplo: 4.20 % al año -> 0.35 % en el mes.
  - Bono del Tesoro a 10 años (GS10) y bonos de empresas (BAA): la fórmula con la
    que Damodaran arma su serie anual, aplicada mes a mes. Con la tasa del mes
    anterior Y0 y la del mes Y1 (en fracción):
        precio = Y0/Y1 × (1 − (1+Y1)^−10) + (1+Y1)^−10
        rendimiento del mes = (precio − 1) + Y0/12
    Es decir: si la tasa sube, el bono que ya se tenía vale menos (pierde
    precio), y además paga un mes de interés. Ejemplo, de 4.0 % a 4.5 %: el
    precio queda en 0.9604 (−3.96 %) y, con 0.33 % de interés, el mes da −3.62 %.

Son datos estimados, no inventados: salen de
tasas reales publicadas, con un método estándar. Juntando los 12 meses de cada
año, se parecen a los de Damodaran (la limpieza lo compara, ver unificar.py).

Cita: "FRED, Federal Reserve Bank of St. Louis"; la serie BAA es © Moody's.
"""
import numpy as np
import pandas as pd

from herramientas import (ANIO_FIN, ANIO_INICIO, a_numero, excluir, filas_finales,
                          guardar, leer_crudo, marcar_nulos, nota, quitar_duplicados,
                          quitar_nulos)

FUENTE = "FRED: tasas de EE.UU."
# Serie de FRED -> clave de la inversión (las mismas claves que se usaban con Damodaran).
SERIES = {"TB3MS": "tbill_3m_usa", "GS10": "bono_tesoro_10a_usa", "BAA": "bonos_empresas_usa"}
SEGURAS = {"tbill_3m_usa", "bono_tesoro_10a_usa"}   # van a data/limpio/seguras/
PLAZO_BONOS = 10   # años del bono en la fórmula de Damodaran


def rendimiento_bono(y0, y1):
    """Rendimiento de un mes de un bono a 10 años, con la tasa anterior y0 y la nueva y1 (fracción).

    Acepta números o columnas completas. y1 debe ser mayor que 0, porque se divide entre
    ella: con una tasa de 0 el resultado sería infinito y nadie lo notaría (fallo temprano,
    28/11/2026). Ninguna tasa de bonos de FRED ha llegado a 0 (la más baja: GS10, 0.62 %).
    """
    if np.any(np.asarray(y1) <= 0):
        raise ValueError("rendimiento_bono: la tasa del mes (y1) debe ser mayor que 0.")
    descuento = (1 + y1) ** -PLAZO_BONOS
    precio = y0 / y1 * (1 - descuento) + descuento
    return (precio - 1) + y0 / 12


def limpiar_fred():
    """Limpia las tasas de FRED y estima el rendimiento de cada mes en dólares.

    Guarda data/limpio/seguras/bonos_usa_mensuales.csv (T-Bill y bono a 10 años) y
    data/limpio/generales/bonos_empresas_mensuales.csv, con clave, mes, la tasa del
    mes, la del mes anterior y el rendimiento estimado.
    Devuelve clave, anio, mes y rendimiento_pct, solo de los años con sus 12 meses.
    """
    columnas_crudo = ["serie", "fecha", "valor"]
    df = pd.concat([leer_crudo("fred_tasas_seguras", FUENTE, columnas_crudo),
                    leer_crudo("fred_bonos_empresas", FUENTE, columnas_crudo)], ignore_index=True)
    df["valor"] = df["valor"].replace(".", "")  # FRED marca con "." un mes sin dato
    df = marcar_nulos(df, ["serie", "fecha", "valor"])
    df = quitar_duplicados(df, ["serie", "fecha"], FUENTE, "tasas de FRED")
    desconocidas = df["serie"].notna() & ~df["serie"].isin(SERIES)
    excluir(FUENTE, "filas de series que no se usan (serie y fecha)",
            df.loc[desconocidas, "serie"] + " " + df.loc[desconocidas, "fecha"].astype(str))
    df = df[~desconocidas].copy()
    df["fecha"] = pd.to_datetime(df["fecha"], format="%Y-%m-%d", errors="coerce")
    df["tasa_pct"] = a_numero(df["valor"], "tasas de FRED", FUENTE)
    df = quitar_nulos(df, ["serie", "fecha", "tasa_pct"], FUENTE, "tasas de FRED")
    df["clave"] = df["serie"].map(SERIES)

    anterior = df.set_index(["clave", "fecha"])["tasa_pct"]
    llave_previa = pd.MultiIndex.from_arrays([df["clave"], df["fecha"] - pd.DateOffset(months=1)])
    df["tasa_mes_anterior_pct"] = anterior.reindex(llave_previa).to_numpy()
    # T-Bill: la tasa del mes. Bonos: la fórmula de Damodaran, calculada solo en sus filas
    # (el T-Bill ha llegado a 0.01 %, y rendimiento_bono no acepta una tasa de 0).
    es_bono = df["clave"] != "tbill_3m_usa"
    y0 = df.loc[es_bono, "tasa_mes_anterior_pct"] / 100
    y1 = df.loc[es_bono, "tasa_pct"] / 100
    df["rendimiento_usd_pct"] = df["tasa_pct"] / 12
    df.loc[es_bono, "rendimiento_usd_pct"] = rendimiento_bono(y0, y1) * 100
    df["anio"] = df["fecha"].dt.year
    df["mes"] = df["fecha"].dt.strftime("%Y-%m")

    fuera = ~df["anio"].between(ANIO_INICIO, ANIO_FIN)
    print(f"   Se dejan fuera {fuera.sum()} meses anteriores a {ANIO_INICIO} o posteriores a "
          f"{ANIO_FIN} (las series empiezan entre 1919 y 1953).")
    df = df[~fuera].dropna(subset=["rendimiento_usd_pct"])
    meses = df.groupby(["clave", "anio"])["mes"].transform("nunique")
    incompletos = df.loc[meses != 12, ["clave", "anio"]].drop_duplicates()
    excluir(FUENTE, "años sin sus 12 meses de tasa (clave y año)",
            [f"{c} {a}" for c, a in incompletos.to_numpy()])
    df = df[meses == 12].sort_values(["clave", "mes"]).reset_index(drop=True)

    columnas = ["clave", "mes", "tasa_pct", "tasa_mes_anterior_pct", "rendimiento_usd_pct"]
    seguras = df["clave"].isin(SEGURAS)
    guardar(df.loc[seguras, columnas], "bonos_usa_mensuales", FUENTE)
    guardar(df.loc[~seguras, columnas], "bonos_empresas_mensuales", FUENTE)
    filas_finales(FUENTE, len(df))
    for clave, grupo in df.groupby("clave"):
        print(f"   {clave}: {grupo['anio'].nunique()} años ({grupo['mes'].min()} a "
              f"{grupo['mes'].max()}); el mes va de {grupo['rendimiento_usd_pct'].min():.2f} % "
              f"a {grupo['rendimiento_usd_pct'].max():.2f} %.")

    nota(FUENTE, "FRED publica la tasa de interés anual promedio de cada mes (TB3MS: T-Bill a "
                 "3 meses; GS10: bono del Tesoro a 10 años; BAA: bonos de empresas con "
                 "calificación Baa de Moody's). No es el precio de un bono, así que el "
                 "rendimiento de cada mes se estima.")
    nota(FUENTE, "T-Bill: rendimiento del mes = tasa ÷ 12 (4.20 % al año -> 0.35 % en el mes).")
    nota(FUENTE, "Bono a 10 años y bonos de empresas: la fórmula de Damodaran, mes a mes. Con "
                 "la tasa del mes anterior Y0 y la del mes Y1: precio = Y0/Y1 × (1 − (1+Y1)^−10) "
                 "+ (1+Y1)^−10, y rendimiento = (precio − 1) + Y0/12. Ejemplo, de 4.0 % a 4.5 %: "
                 "el precio queda en 0.9604 (−3.96 %) y, con 0.33 % de interés, el mes da −3.62 %.")
    nota(FUENTE, "Son datos estimados, no inventados: salen de tasas reales publicadas por la "
                 "Reserva Federal, con el mismo método que usa Damodaran para su serie anual. "
                 "No son el precio de un bono específico.")
    nota(FUENTE, "Fuente: FRED, Federal Reserve Bank of St. Louis (la serie BAA es © Moody's).")
    return df[["clave", "anio", "mes", "rendimiento_usd_pct"]].rename(
        columns={"rendimiento_usd_pct": "rendimiento_pct"})
