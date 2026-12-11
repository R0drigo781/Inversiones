"""
Relaciones entre variables para los mapas de calor.

Desde el 26/11/2026 (fase M3, análisis mensual) los dos mapas usan MESES: cerca
de 300 datos por inversión en lugar de 25 años.

Mapa A - "¿Se mueven juntas?"
    Correlación entre los rendimientos reales mensuales de las inversiones
    principales y las bolsas del mundo (índices oficiales de la OCDE). Sirve para hablar de
    diversificación: dos inversiones que no se mueven juntas se protegen
    entre sí.

Mapa B - "¿Qué influye en las ganancias?"
    Correlación de cada inversión contra tres factores de cada mes: cuánto
    subió el dólar contra el peso, la inflación de México y lo que pagó CETES 28
    ese mes (apoyo/indicadores_mensuales.csv y la fila de CETES 28).

Cálculo
    - Pearson con los meses que tengan las dos series (bitcoin solo tiene de
      2015 a 2025). Se exige un mínimo de MINIMO_MESES meses en común (96 = 8
      años, el mismo mínimo de antes).
    - Spearman (por orden de los valores) como comprobación: si los dos
      coinciden, unos cuantos meses extremos no están cambiando el resultado.
    - Cada valor se traduce a una frase sencilla.
    - La tabla larga trae meses_en_comun y, para el tablero, anios_en_comun
      (= meses / 12, exacto porque solo hay años completos).

Aclaraciones para el reporte: son a lo más 300 meses por inversión, así que las
relaciones son orientativas; "moverse juntas" no significa que una cause la
otra; y las bolsas de la OCDE dan el promedio de cada mes, lo que suaviza un
poco su relación con las demás.
"""
import pandas as pd

from herramientas import CETES_REPETIDOS, MESES_POR_ANIO

MINIMO_MESES = 96  # 8 años
# Nombres cortos para los mapas de calor.
NOMBRES_CORTOS = {
    "cetes_28": "CETES 28 días",
    "tbill_3m_usa": "Bonos EE.UU. 3 meses",
    "bono_tesoro_10a_usa": "Bonos EE.UU. 10 años",
    "sp500": "Bolsa EE.UU. (S&P 500)",
    "bolsa_usa": "Bolsa EE.UU. (OCDE)",
    "bolsa_mexico": "Bolsa México (OCDE)",
    "bonos_empresas_usa": "Bonos de empresas EE.UU.",
    "oro": "Oro",
    "bitcoin": "Bitcoin",
    "bolsa_reino_unido": "Bolsa Reino Unido (OCDE)",
    "bolsa_alemania": "Bolsa Alemania (OCDE)",
    "bolsa_zona_euro": "Bolsa zona euro (OCDE)",
    "bolsa_japon": "Bolsa Japón (OCDE)",
}
FACTORES = {
    "variacion_dolar_pct": "Subida del dólar",
    "inflacion_pct": "Inflación en México",
    "cetes_28_pct": "Tasa de CETES",   # lo que pagó CETES 28 en el mes (en pesos)
}


def frase(valor):
    """Traduce una correlación a palabras simples."""
    if pd.isna(valor):
        return "no hay suficientes datos para saberlo"
    if valor >= 0.7:
        return "casi siempre se mueven juntas"
    if valor >= 0.4:
        return "suelen moverse juntas"
    if valor > -0.4:
        return "no tienen mucha relación"
    return "cuando una sube, la otra suele bajar"


def frase_factor(valor):
    """Traduce la correlación de una inversión contra un factor."""
    if pd.isna(valor):
        return "no hay suficientes datos para saberlo"
    if valor >= 0.7:
        return "casi siempre gana más cuando este factor sube"
    if valor >= 0.4:
        return "suele ganar más cuando este factor sube"
    if valor > -0.4:
        return "no depende mucho de este factor"
    if valor > -0.7:
        return "suele ganar menos cuando este factor sube"
    return "casi siempre gana menos cuando este factor sube"


def tabla_ancha(mensual, claves):
    """Rendimientos reales con un renglón por mes y una columna por inversión."""
    datos = mensual[mensual["clave"].isin(claves)]
    ancha = datos.pivot(index="mes", columns="clave", values="rendimiento_real_pct")
    return ancha[[c for c in claves if c in ancha.columns]]


def en_formato_largo(pearson, spearman, comunes, columna_a, columna_b):
    """Convierte las matrices en una tabla con una fila por pareja."""
    pearson = pearson.rename_axis(index=None, columns=None)
    largo = pearson.stack(future_stack=True).rename("pearson").reset_index()
    largo.columns = [columna_a, columna_b, "pearson"]
    largo["spearman"] = spearman.stack(future_stack=True).to_numpy()
    largo["meses_en_comun"] = comunes.stack(future_stack=True).to_numpy()
    largo["anios_en_comun"] = largo["meses_en_comun"] // MESES_POR_ANIO
    return largo


def meses_en_comun(a, b):
    """Matriz con cuántos meses tienen dato las dos series de cada pareja."""
    return pd.DataFrame({ca: {cb: int((a[ca].notna() & b[cb].notna()).sum()) for cb in b.columns}
                         for ca in a.columns}).T


def mapa_inversiones(mensual):
    """Mapa A: correlaciones entre inversiones, por mes. Devuelve (matriz Pearson, tabla larga)."""
    claves = [c for c in NOMBRES_CORTOS if c not in CETES_REPETIDOS]
    ancha = tabla_ancha(mensual, claves)
    pearson = ancha.corr(method="pearson", min_periods=MINIMO_MESES)
    spearman = ancha.corr(method="spearman", min_periods=MINIMO_MESES)
    largo = en_formato_largo(pearson, spearman, meses_en_comun(ancha, ancha),
                             "clave_a", "clave_b")
    largo = largo[largo["clave_a"] != largo["clave_b"]]
    largo.insert(1, "inversion_a", largo["clave_a"].map(NOMBRES_CORTOS))
    largo.insert(3, "inversion_b", largo["clave_b"].map(NOMBRES_CORTOS))
    largo["frase"] = largo["pearson"].map(frase)
    return pearson.rename(index=NOMBRES_CORTOS, columns=NOMBRES_CORTOS), largo.reset_index(drop=True)


def mapa_factores(mensual, indicadores):
    """Mapa B: correlación de cada inversión con el dólar, la inflación y CETES, por mes.

    indicadores: apoyo/indicadores_mensuales.csv (mes, variacion_dolar_pct, inflacion_pct).
    Devuelve (matriz Pearson inversión × factor, tabla larga).
    """
    claves = [c for c in NOMBRES_CORTOS if c not in CETES_REPETIDOS]
    ancha = tabla_ancha(mensual, claves)
    # Los tres factores son iguales para todas las inversiones del mismo mes.
    cetes = (mensual[mensual["clave"] == "cetes_28"].set_index("mes")["rendimiento_pesos_pct"]
             .rename("cetes_28_pct"))
    factores = (indicadores.set_index("mes")[["variacion_dolar_pct", "inflacion_pct"]]
                .join(cetes).reindex(ancha.index))
    pearson = pd.DataFrame({f: ancha.corrwith(factores[f], method="pearson") for f in FACTORES})
    spearman = pd.DataFrame({f: ancha.corrwith(factores[f], method="spearman") for f in FACTORES})
    comunes = meses_en_comun(ancha, factores)
    # corrwith no tiene min_periods: se aplica aquí la misma regla de meses mínimos.
    pearson = pearson.where(comunes >= MINIMO_MESES)
    spearman = spearman.where(comunes >= MINIMO_MESES)
    largo = en_formato_largo(pearson, spearman, comunes, "clave", "factor")
    largo.insert(1, "inversion", largo["clave"].map(NOMBRES_CORTOS))
    largo.insert(3, "factor_nombre", largo["factor"].map(FACTORES))
    largo["frase"] = largo["pearson"].map(frase_factor)
    matriz = pearson.rename(index=NOMBRES_CORTOS, columns=FACTORES)
    return matriz, largo
