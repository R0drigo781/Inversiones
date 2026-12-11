"""
Limpieza de los tipos de cambio del Banco Central Europeo (data/crudo/apoyo/bce_divisas.csv).

El BCE da cuántos pesos, libras y yenes vale un euro. Para pasar a pesos las
empresas que cotizan en euros, libras o yenes se necesita cuántos pesos vale
cada una de esas monedas:
  - pesos por euro  = MXN por euro (dato directo)
  - pesos por libra = (MXN por euro) ÷ (GBP por euro)
  - pesos por yen   = (MXN por euro) ÷ (JPY por euro)
Las dos últimas se llaman tipos de cambio cruzados: se pasa por el euro porque
el BCE no publica la libra ni el yen contra el peso.

Variación anual = tipo de cambio del último día hábil de diciembre contra el
del año anterior. Es la misma regla que el dólar de Banxico.
"""
import pandas as pd

from herramientas import (ANIO_FIN, ANIO_INICIO, DatosFaltantes, a_numero,
                          aviso, excluir, filas_finales, guardar, leer_crudo,
                          marcar_nulos, nota, quitar_duplicados, quitar_nulos)

FUENTE = "BCE: euro, libra y yen"
# Moneda de las empresas -> moneda del BCE que se divide entre los pesos por euro
# (None: el dato ya viene en pesos por euro).
CRUCES = {"EUR": None, "GBP": "GBP", "JPY": "JPY"}

# Comparación hecha una sola vez (17/11/2026) contra los tipos de cambio de Yahoo
# Finance, que se usaban antes, en los años en que existen las dos fuentes.
COMPARACION_YAHOO = (
    "Se comparó contra Yahoo Finance, la fuente anterior, en los diciembres de 2004 a "
    "2025. La diferencia típica en el tipo de cambio fue de 0.1 % a 0.6 %. La máxima fue "
    "de 2.1 % en el euro (2006 a 2010) y de 1.4 % en la libra (2007). En la variación "
    "anual, la diferencia más grande fue de 2.0 puntos en el euro y de 1.0 punto en la "
    "libra. Las diferencias se deben a que el BCE fija un tipo de referencia diario a las "
    "14:15 de Fráncfort y Yahoo usa el cierre del mercado. Yahoo, además, solo tenía datos "
    "desde finales de 2003 (euro y yen) y de 2004 (libra).")


def limpiar_divisas():
    """Pesos por euro, por libra y por yen: cierre de cada año y su variación.

    Guarda data/limpio/apoyo/divisas_anuales.csv con moneda, anio, pesos_por_unidad
    (al cierre del año) y variacion_pct (cuánto subió esa moneda contra el peso), y
    (26/11/2026) data/limpio/apoyo/divisas_mensuales.csv, lo mismo para cada mes.
    Devuelve (moneda, anio y variacion_pct; moneda, mes y variacion_pct).
    """
    df = leer_crudo("bce_divisas", FUENTE, ["moneda", "fecha", "unidades_por_euro"])
    df = marcar_nulos(df, ["moneda", "fecha", "unidades_por_euro"])
    df = quitar_duplicados(df, ["moneda", "fecha"], FUENTE, "tipos de cambio")
    df["fecha"] = pd.to_datetime(df["fecha"], format="%Y-%m-%d", errors="coerce")
    df["valor"] = a_numero(df["unidades_por_euro"], "tipos de cambio", FUENTE)
    df = quitar_nulos(df, ["moneda", "fecha", "valor"], FUENTE, "tipos de cambio")
    no_positivo = df["valor"] <= 0
    excluir(FUENTE, "tipos de cambio en cero o negativos (moneda y fecha)",
            df.loc[no_positivo, "moneda"] + " " + df.loc[no_positivo, "fecha"].dt.strftime("%Y-%m-%d"))
    df = df[~no_positivo]

    diario = df.pivot(index="fecha", columns="moneda", values="valor").sort_index()
    if "MXN" not in diario:
        raise DatosFaltantes("Falta el peso (MXN) en bce_divisas.csv.")

    partes, partes_mes = [], []
    todos = pd.period_range("2000-01", f"{ANIO_FIN}-12", freq="M").strftime("%Y-%m")
    for moneda, divisor in CRUCES.items():
        if divisor is not None and divisor not in diario:
            aviso(f"falta {divisor} en bce_divisas.csv; no se puede calcular {moneda}.")
            continue
        pesos = diario["MXN"] if divisor is None else diario["MXN"] / diario[divisor]
        pesos = pesos.dropna()
        # Cierre de cada mes (26/11/2026, análisis mensual): último día con dato del mes.
        cierre_mes = pesos.groupby(pesos.index.strftime("%Y-%m")).last().reindex(todos)
        partes_mes.append(pd.DataFrame({
            "moneda": moneda, "mes": todos,
            "pesos_por_unidad": cierre_mes.to_numpy(),
            "variacion_pct": cierre_mes.pct_change(fill_method=None).to_numpy() * 100,
        }))
        # Cierre: último día con dato de cada año; solo cuenta si cae en diciembre.
        ultimo = pesos.groupby(pesos.index.year).tail(1)
        sin_diciembre = ultimo[ultimo.index.month != 12]
        excluir(FUENTE, f"años de {moneda} cuyo último dato no es de diciembre (año)",
                [str(f.year) for f in sin_diciembre.index])
        cierre = ultimo[ultimo.index.month == 12]
        cierre.index = cierre.index.year
        cierre = cierre.reindex(range(cierre.index.min(), cierre.index.max() + 1))
        partes.append(pd.DataFrame({
            "moneda": moneda, "anio": cierre.index,
            "pesos_por_unidad": cierre.to_numpy(),
            "variacion_pct": cierre.pct_change(fill_method=None).to_numpy() * 100,
        }))

    anual = pd.concat(partes, ignore_index=True)
    anual = anual[anual["anio"].between(ANIO_INICIO, ANIO_FIN)].reset_index(drop=True)
    for moneda, grupo in anual.groupby("moneda"):
        faltan = sorted(set(range(ANIO_INICIO, ANIO_FIN + 1))
                        - set(grupo.dropna(subset=["variacion_pct"])["anio"]))
        if faltan:
            aviso(f"{moneda}: faltan años de variación: {faltan}")
        print(f"   {moneda}: variación anual de {grupo['anio'].min()} a {grupo['anio'].max()}.")
    anual = anual.dropna(subset=["variacion_pct"])

    nota(FUENTE, "El BCE publica cuántos pesos, libras y yenes vale un euro. Pesos por libra "
                 "= pesos por euro ÷ libras por euro; pesos por yen = pesos por euro ÷ "
                 "yenes por euro (tipo de cambio cruzado).")
    nota(FUENTE, "Variación anual = tipo de cambio del último día hábil de diciembre contra "
                 "el del año anterior, igual que el dólar de Banxico.")
    nota(FUENTE, COMPARACION_YAHOO)
    nota(FUENTE, "Fuente: Banco Central Europeo (BCE), https://data.ecb.europa.eu")
    guardar(anual[["moneda", "anio", "pesos_por_unidad", "variacion_pct"]].round(4),
            "divisas_anuales", FUENTE)

    mensual = pd.concat(partes_mes, ignore_index=True)
    mensual = mensual[mensual["mes"].str[:4].astype(int).between(ANIO_INICIO, ANIO_FIN)]
    mensual = mensual.reset_index(drop=True)
    vacias = mensual[mensual["variacion_pct"].isna()]
    if not vacias.empty:
        aviso(f"divisas mensuales incompletas: {(vacias['moneda'] + ' ' + vacias['mes']).tolist()[:12]}")
    nota(FUENTE, "Por mes (análisis mensual): variación = último dato de cada mes contra el "
                 "del mes anterior. Juntar los 12 meses da la variación del año.")
    guardar(mensual.round(4), "divisas_mensuales", FUENTE)
    filas_finales(FUENTE, len(diario))
    return anual[["moneda", "anio", "variacion_pct"]], mensual[["moneda", "mes", "variacion_pct"]]
