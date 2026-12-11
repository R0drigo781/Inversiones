"""
Comprobaciones del análisis: revisan que los resultados tengan sentido.

Cada comprobación es una función pequeña (28/11/2026; antes eran 11 bloques dentro de una
sola función de main.py). Recibe los resultados (Resultados) y regresa una Comprobacion:
si salió bien, la frase para la pantalla si salió bien o mal, y la frase para el reporte.
revisar_todo() las corre en el orden de COMPROBACIONES, imprime cada una y regresa las
frases de la sección 8 de reporte_analisis.md.

Si una falla, solo se avisa: los resultados sí se guardan y el análisis termina con 0.
"""
from typing import NamedTuple

import numpy as np
import pandas as pd

from herramientas import (ANIOS_CONFIANZA, LUGARES_TABLERO, MESES_POR_ANIO, MONTO_INICIAL,
                          REFERENCIA, comprobar)
from metricas import caida_maxima, promedio_geometrico

# Margen para comparar la tabla anual contra la mensual: las dos se guardan con 4
# decimales, así que el redondeo deja diferencias de hasta 0.0002 puntos (medido el 26/11/2026).
REDONDEO = 0.001


class Resultados(NamedTuple):
    """Lo que se revisa: las dos tablas limpias, las métricas y los tops 1 y 2."""
    tabla: pd.DataFrame      # rendimientos_anuales.csv
    mensual: pd.DataFrame    # rendimientos_mensuales.csv
    metricas: pd.DataFrame   # una fila por inversión, con semáforo y seguridad
    top1: pd.DataFrame
    top2: pd.DataFrame


class Comprobacion(NamedTuple):
    """El resultado de una comprobación."""
    ok: bool        # True si salió bien
    bien: str       # lo que se imprime si salió bien
    mal: str        # lo que se imprime (y se cuenta como aviso) si salió mal
    reporte: str    # la frase del reporte, sin el ✅ o ❌


def sin_cetes(metricas):
    """Las métricas sin los 4 plazos de CETES, con la clave como índice."""
    return metricas[~metricas["clave"].str.startswith("cetes_")].set_index("clave")


def cetes_da_cero(r):
    """CETES 28 es la referencia: su ganancia por riesgo contra sí mismo debe ser 0."""
    ganancia_por_riesgo = r.metricas.set_index("clave").loc[REFERENCIA, "ganancia_por_riesgo"]
    return Comprobacion(
        abs(ganancia_por_riesgo) < 1e-9,
        "CETES 28 tiene ganancia por riesgo de 0 (es la referencia).",
        f"CETES 28 debería dar 0 y da {ganancia_por_riesgo}.",
        "CETES 28 contra sí mismo da 0.")


def cetes_gana_lo_esperado(r):
    """CETES 28 ganó de 1 a 3 % real al año, como se espera de una inversión sin riesgo."""
    ganancia = r.metricas.set_index("clave").loc[REFERENCIA, "ganancia_anual_real_pct"]
    return Comprobacion(
        1 <= ganancia <= 3,
        f"CETES 28 ganó {ganancia:.2f} % real al año (esperado 1 a 3 %).",
        f"CETES 28 ganó {ganancia:.2f} % real al año, fuera de lo esperado (1 a 3 %).",
        f"CETES 28 ganó {ganancia:.2f} % real al año (esperado 1 a 3 %).")


def cetes_fuera_de_la_cima(r):
    """Ningún plazo de CETES debe quedar en los primeros lugares del Top 1."""
    cetes_arriba = r.top1.head(LUGARES_TABLERO)["clave"].str.startswith("cetes_").sum()
    return Comprobacion(
        cetes_arriba == 0,
        f"Ningún plazo de CETES aparece en los primeros {LUGARES_TABLERO} del Top 1.",
        f"{cetes_arriba} plazos de CETES aparecen en los primeros lugares del Top 1.",
        "Ningún plazo de CETES se dispara al primer lugar del Top 1.")


def sp500_como_la_historia(r):
    """El S&P 500 en dólares debe ganar de 6 a 10 % al año (su historia es de 7 a 9 %)."""
    sp500 = r.tabla[r.tabla["clave"] == "sp500"].sort_values("anio")
    ganancia_usd = promedio_geometrico(sp500["rendimiento_original_pct"])
    desde, hasta = sp500["anio"].min(), sp500["anio"].max()
    return Comprobacion(
        6 <= ganancia_usd <= 10,
        f"S&P 500 en dólares {desde}-{hasta}: {ganancia_usd:.2f} % al año (Yahoo ^SP500TR, "
        "con dividendos; histórico de 7 a 9 %).",
        f"S&P 500 en dólares da {ganancia_usd:.2f} % al año, revisar.",
        f"S&P 500 en dólares: {ganancia_usd:.2f} % al año de {desde} a {hasta}.")


def oro_a_mano(r):
    """Los $10,000 en oro, calculados año por año "a mano", deben dar lo mismo que el análisis."""
    oro = r.tabla[r.tabla["clave"] == "oro"].sort_values("anio")
    a_mano = MONTO_INICIAL
    for rendimiento in oro["rendimiento_real_pct"]:  # año por año, como se haría a mano
        a_mano *= 1 + rendimiento / 100
    calculado = r.metricas.set_index("clave").loc["oro", "valor_final_10000"]
    return Comprobacion(
        np.isclose(a_mano, calculado),
        f"$10,000 en oro calculados año por año = ${a_mano:,.2f} (coincide).",
        f"$10,000 en oro: a mano ${a_mano:,.2f} contra ${calculado:,.2f}.",
        f"$10,000 en oro revisados año por año: ${a_mano:,.2f}.")


def confianza_con_cinco_anios(r):
    """En el Top 2, una empresa con 5 años conserva exactamente la mitad de su puntaje."""
    cinco = r.top2[r.top2["anios_historia"] == 5]
    ok = (not cinco.empty and np.allclose(cinco["confianza"], 0.5)
          and np.allclose(cinco["puntaje_final"], cinco["puntaje_seguridad"] * 0.5, atol=0.01))
    return Comprobacion(
        ok,
        "Las empresas con 5 años conservan exactamente la mitad de su puntaje.",
        "El factor de confianza de las empresas con 5 años no da 0.5.",
        f"Confianza: con 5 años se conserva la mitad del puntaje; con {ANIOS_CONFIANZA} o más, "
        "todo.")


def riesgo_usado_es_el_propio(r):
    """Con 10 años o más, el riesgo de pérdida usado para ordenar no se mezcla con el típico."""
    largas = r.metricas["anios_historia"] >= ANIOS_CONFIANZA
    ok = np.allclose(r.metricas.loc[largas, "riesgo_perdida_usado_pct"],
                     r.metricas.loc[largas, "riesgo_perdida_pct"])
    return Comprobacion(
        ok,
        f"Con {ANIOS_CONFIANZA} años o más, el riesgo de pérdida usado es el propio.",
        f"Hay inversiones con {ANIOS_CONFIANZA} años o más cuyo riesgo de pérdida usado no es "
        "el propio.",
        f"Con {ANIOS_CONFIANZA} años o más, el riesgo de pérdida usado para ordenar es el "
        "propio (no se ajusta).")


def todas_tienen_lugar(r):
    """Ninguna inversión tiene riesgo de pérdida usado de 0: todas tienen lugar en el Top 1."""
    ceros = int((r.metricas["riesgo_perdida_usado_pct"] <= 0).sum())
    nunca_perdieron = r.metricas.loc[r.metricas["riesgo_perdida_pct"] == 0, "inversion"].tolist()
    nombres = ", ".join(nunca_perdieron) or "ninguna"
    return Comprobacion(
        ceros == 0 and r.metricas["ganancia_por_riesgo"].notna().all(),
        "Ninguna inversión tiene riesgo de pérdida usado de 0: todas tienen lugar en el Top 1 "
        f"(nunca perdieron: {nombres}).",
        f"{ceros} inversiones tienen riesgo de pérdida usado de 0 o sin valor.",
        f"Las que nunca perdieron ({nombres}) también tienen lugar en el Top 1, porque con "
        "pocos años su riesgo de pérdida se mezcla con el típico.")


def doce_meses_por_anio(r):
    """Cada inversión tiene 12 meses por cada año (la tabla mensual solo trae años completos)."""
    return Comprobacion(
        (r.metricas["meses_historia"] == MESES_POR_ANIO * r.metricas["anios_historia"]).all(),
        "Cada inversión tiene 12 meses por cada año de la tabla anual.",
        "Hay inversiones cuyos meses no son 12 × sus años.",
        "El riesgo se mide con 12 meses por cada año de historia (solo hay años completos).")


def ganancia_igual_por_meses(r):
    """Juntar los meses da la misma ganancia al año (sin CETES: su año es el promedio de sus subastas)."""
    fijas = sin_cetes(r.metricas)
    por_mes = (r.mensual[r.mensual["clave"].isin(fijas.index)]
               .groupby("clave")["rendimiento_real_pct"])
    ganancia_mes = (por_mes.apply(lambda reales: (1 + reales / 100).prod())
                    ** (1 / fijas["anios_historia"]) - 1) * 100
    diferencia = (ganancia_mes - fijas["ganancia_anual_real_pct"]).abs().max()
    # Las dos tablas se guardan con 4 decimales: el redondeo deja diferencias de 0.0001.
    return Comprobacion(
        diferencia < REDONDEO,
        "La ganancia al año juntando los meses es la misma que con los años (diferencia "
        f"máxima {diferencia:.4f} puntos, por el redondeo a 4 decimales).",
        f"La ganancia juntando los meses difiere {diferencia:.4f} puntos de la anual.",
        "La ganancia al año es la misma juntando los meses (sin contar CETES, cuyo año es el "
        "promedio de sus subastas).")


def caida_por_meses_mas_profunda(r):
    """La caída máxima mes a mes nunca es menor que la de fin de año (los diciembres están en los meses)."""
    fijas = sin_cetes(r.metricas)
    anual = r.tabla[~r.tabla["clave"].str.startswith("cetes_")].sort_values(["clave", "anio"])
    caida_anual = anual.groupby("clave")["rendimiento_real_pct"].apply(caida_maxima)
    menos_profunda = int((fijas["caida_maxima_pct"]
                          > caida_anual.reindex(fijas.index) + REDONDEO).sum())
    return Comprobacion(
        menos_profunda == 0,
        "La caída máxima medida mes a mes es igual o más profunda que la de fin de año en "
        "todas las inversiones (con 0.001 puntos de margen por el redondeo).",
        f"{menos_profunda} inversiones tienen una caída mes a mes menor que la anual.",
        "La caída máxima mes a mes nunca es menor que la de fin de año (los fines de año "
        "también están en la serie mensual).")


# En este orden se imprimen y aparecen en el reporte.
COMPROBACIONES = [cetes_da_cero, cetes_gana_lo_esperado, cetes_fuera_de_la_cima,
                  sp500_como_la_historia, oro_a_mano, confianza_con_cinco_anios,
                  riesgo_usado_es_el_propio, todas_tienen_lugar, doce_meses_por_anio,
                  ganancia_igual_por_meses, caida_por_meses_mas_profunda]


def revisar_todo(resultados):
    """Corre las comprobaciones en orden, imprime cada una y regresa las frases del reporte."""
    textos = []
    for revisar in COMPROBACIONES:
        comprobacion = revisar(resultados)
        ok = comprobar(comprobacion.ok, comprobacion.bien, comprobacion.mal)
        textos.append(f"{'✅' if ok else '❌'} {comprobacion.reporte}")
    return textos
