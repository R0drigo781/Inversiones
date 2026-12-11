"""
Los tres tops del proyecto y el semáforo de clasificación.

Top 1 - Mejor relación entre ganancia y riesgo
    (Nombre desde el 26/11/2026; antes "Mayor ganancia con
    menor riesgo de pérdida" o "Gana más, asusta menos". Con el riesgo medido por mes,
    7 de los 10 primeros son 🟡: ganan tanto que su relación es muy buena aunque caigan
    más que la típica. Es una relación; el Top 2 mide la seguridad y el Top 3 la ganancia.
    El cálculo no cambió.)
    Todas las inversiones (fijas, bolsas y TODAS las empresas, sin filtro
    de años), ordenadas por ganancia_por_riesgo: "por cada punto de riesgo
    de pérdida, cuánto ganas de más que en CETES" (ver metricas.py). Desde
    el 24/11/2026 se divide entre el riesgo de pérdida y no entre la
    volatilidad, porque la volatilidad también castiga los años muy buenos.
    Las de menos de 10 años (120 meses) llevan el aviso "poca historia",
    porque con pocos años el resultado puede ser suerte, y su riesgo de
    pérdida se mezcla con el típico (riesgo_perdida_usado_pct).
    Desde el 26/11/2026 (análisis mensual) el riesgo de pérdida se mide por
    mes (ver metricas.py); la ganancia sigue siendo la del año.

Top 2 - Mayor seguridad
    Todas las inversiones. Puntaje de seguridad de 0 a 100 con cuatro
    componentes en partes iguales, cada uno como percentil (100 = la más
    segura de todas): volatilidad baja, pocos meses con pérdida, peor mes menos
    malo y caída máxima menor (desde el 26/11/2026, todo medido por mes; antes,
    por año). Aquí cuenta la historia:
        confianza     = mínimo(meses, 120) / 120   (= mínimo(años, 10) / 10)
        puntaje final = puntaje de seguridad × confianza
    Una empresa con 5 años (60 meses) conserva la mitad de su puntaje; con 10
    o más, todo.

Top 3 - Empresas con mayor ganancia
    Solo empresas, todas sin importar sus años, ordenadas por ganancia anual
    real. Se muestra cuántos años tiene cada una.

Semáforo (aparece en los tres tops), en este orden:
    ⚫ Segura pero lenta: volatilidad de 5 % o menos (casi no sube ni baja,
       como CETES) Y le ganó a CETES por menos de 1 punto. Si algo casi no
       se mueve pero gana mucho más que CETES, no es "lenta" y sigue con
       las reglas de abajo.
    🔴 No convino: le ganó a CETES por menos de 1 punto al año (o perdió
       contra CETES). Para ganar lo mismo que en CETES no valía la pena
       aguantar más riesgo.
    🟢 La mejor zona: le ganó a CETES por 1 punto o más, con riesgo de
       pérdida (el usado en el Top 1) menor o igual al típico.
    🟡 Gana, pero asusta: le ganó a CETES por 1 punto o más, pero con riesgo
       de pérdida mayor al típico.
    El riesgo de pérdida típico es la mediana de todas las inversiones
    (17.99 % el 26/11/2026, medido por mes; por año era 14.23 %). Antes del
    24/11 se usaba la volatilidad.
    Nota: el límite de "segura" es fijo (5 % de volatilidad) y no la
    mediana, porque la mediana la marcan las empresas y con ella los bonos
    de EE.UU., que en pesos llegaron a caer más de 40 %, parecían "seguros".
"""
import numpy as np

from herramientas import ANIOS_CONFIANZA, MESES_CONFIANZA

RIESGO_SEGURA = 5  # % de volatilidad máxima para considerarla "segura" (CETES ronda 2.5 %)
MARGEN_CETES = 1   # puntos al año que debe ganarle a CETES para que valga la pena

ZONAS = {
    "gris": ("⚫", "Segura pero lenta", "Tranquila, pero apenas le gana a la inflación."),
    "rojo": ("🔴", "No convino", "Ganó lo mismo o menos que CETES; no valía la pena el riesgo."),
    "verde": ("🟢", "La mejor zona", "Ganó más que CETES sin sustos grandes."),
    "amarillo": ("🟡", "Gana, pero asusta", "Ganó más que CETES, pero con caídas fuertes en el camino."),
}
COMPONENTES_SEGURIDAD = {
    # columna -> True si un valor MÁS ALTO es más seguro (todas medidas por mes)
    "volatilidad_pct": False,
    "pct_meses_con_perdida": False,
    "peor_mes_pct": True,
    "caida_maxima_pct": True,  # es negativa: -10 es más seguro que -60
}


def zona_de(ventaja, volatilidad, riesgo_perdida, tipico):
    """Devuelve la zona del semáforo de una inversión.

    riesgo_perdida es el usado en el Top 1; tipico, la mediana de todas.
    """
    if volatilidad <= RIESGO_SEGURA and ventaja < MARGEN_CETES:
        return "gris"
    if ventaja < MARGEN_CETES:
        return "rojo"
    return "verde" if riesgo_perdida <= tipico else "amarillo"


def agregar_semaforo(metricas, tipico):
    """Agrega las columnas zona, zona_icono, zona_nombre y zona_mensaje."""
    zonas = [zona_de(v, vol, rp, tipico) for v, vol, rp in
             zip(metricas["ventaja_vs_cetes_pct"], metricas["volatilidad_pct"],
                 metricas["riesgo_perdida_usado_pct"])]
    metricas = metricas.assign(zona=zonas)
    for i, columna in enumerate(["zona_icono", "zona_nombre", "zona_mensaje"]):
        metricas[columna] = metricas["zona"].map(lambda z: ZONAS[z][i])
    return metricas


def aviso_historia(anios):
    """Texto de aviso para inversiones con menos de 10 años de datos."""
    return f"⚠️ poca historia ({anios} años)" if anios < ANIOS_CONFIANZA else ""


def numerar(df):
    """Agrega la columna lugar (1, 2, 3...) al inicio."""
    df = df.reset_index(drop=True)
    df.insert(0, "lugar", np.arange(1, len(df) + 1))
    return df


def top_ganancia_riesgo(metricas):
    """Top 1: todas las inversiones por ganancia por cada punto de riesgo de pérdida."""
    top = metricas.dropna(subset=["ganancia_por_riesgo"]).sort_values(
        ["ganancia_por_riesgo", "anios_historia"], ascending=[False, False])
    top = top.assign(aviso=top["anios_historia"].map(aviso_historia))
    return numerar(top)


def puntaje_seguridad(metricas):
    """Agrega los percentiles de seguridad, el puntaje, la confianza y el puntaje final."""
    metricas = metricas.copy()
    columnas = []
    for columna, alto_es_seguro in COMPONENTES_SEGURIDAD.items():
        nombre = f"seguridad_{columna}"
        # rank(pct=True): 1 = el valor más alto. Si lo seguro es un valor bajo,
        # se ordena al revés. Los empates reciben el promedio de sus lugares.
        metricas[nombre] = metricas[columna].rank(pct=True, ascending=alto_es_seguro) * 100
        columnas.append(nombre)
    metricas["puntaje_seguridad"] = metricas[columnas].mean(axis=1)
    metricas["confianza"] = metricas["meses_historia"].clip(upper=MESES_CONFIANZA) / MESES_CONFIANZA
    metricas["puntaje_final"] = metricas["puntaje_seguridad"] * metricas["confianza"]
    return metricas


def top_seguridad(metricas):
    """Top 2: todas las inversiones por puntaje de seguridad × confianza.

    metricas ya debe traer las columnas de puntaje_seguridad().
    """
    top = metricas.sort_values(
        ["puntaje_final", "anios_historia"], ascending=[False, False])
    top = top.assign(aviso=top["anios_historia"].map(aviso_historia))
    return numerar(top)


def top_empresas(metricas):
    """Top 3: todas las empresas por ganancia anual real."""
    top = metricas[metricas["categoria"] == "empresa"].sort_values(
        ["ganancia_anual_real_pct", "anios_historia"], ascending=[False, False])
    top = top.assign(aviso=top["anios_historia"].map(aviso_historia))
    return numerar(top)


def columnas_top(top, extra):
    """Columnas que se guardan en cada top, en orden de lectura."""
    base = ["lugar", "inversion", "clave", "categoria", "pais", "sector", "indice"]
    final = ["ganancia_anual_real_pct", "riesgo_perdida_pct", "volatilidad_pct",
             "riesgo_perdida_usado_pct", "ventaja_vs_cetes_pct",
             "ganancia_por_riesgo", "valor_final_10000", "pct_meses_con_perdida",
             "peor_mes_pct", "peor_mes", "caida_maxima_pct", "pct_anios_con_perdida",
             "peor_anio_pct", "anios_gano_a_cetes", "anios_historia", "meses_historia",
             "primer_anio", "ultimo_anio", "aviso",
             "zona_icono", "zona_nombre", "zona_mensaje"]
    return top[base + extra + [c for c in final if c not in extra]]


def redondear(df, decimales=2):
    """Redondea las columnas numéricas con decimales para que el CSV sea legible."""
    df = df.copy()
    flotantes = df.select_dtypes("float").columns
    df[flotantes] = df[flotantes].round(decimales)
    return df


def armar_tops(metricas, tipico):
    """Devuelve (top1, top2, top3, métricas con semáforo y seguridad).

    tipico: riesgo de pérdida típico (mediana), de metricas.calcular_metricas().
    """
    metricas = agregar_semaforo(metricas, tipico)
    metricas = puntaje_seguridad(metricas)
    top1 = columnas_top(top_ganancia_riesgo(metricas), ["ganancia_por_riesgo"])
    top2 = columnas_top(top_seguridad(metricas),
                        ["puntaje_final", "puntaje_seguridad", "confianza"]
                        + [f"seguridad_{c}" for c in COMPONENTES_SEGURIDAD])
    top3 = columnas_top(top_empresas(metricas), ["ganancia_anual_real_pct"])
    return (redondear(top1), redondear(top2), redondear(top3),
            redondear(metricas, 4))
