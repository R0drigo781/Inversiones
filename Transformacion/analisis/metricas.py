"""
Medidas de ganancia y riesgo de cada inversión.

Todo se calcula con el rendimiento REAL en pesos (en pesos y descontando la
inflación). Cada inversión se compara contra CETES 28 en sus mismos años:
bitcoin, por ejemplo, contra CETES de 2015 a 2025.

Desde el 26/11/2026 (fase M3, análisis mensual): LA GANANCIA SE MIDE POR AÑO Y
EL RIESGO POR MES. Juntar los 12 meses da lo mismo que el año (se comprobó en la
limpieza), así que la ganancia no cambia; el riesgo, en cambio, se mide con ~300
meses en lugar de 25 años y ya se ven las caídas dentro del año. Ejemplo,
Constellation: por años nunca perdió (3 de 3 años con ganancia, riesgo de
pérdida 0 %); por meses perdió en 13 de 36 meses y llegó a caer 33.6 %.

Medidas por AÑO (rendimientos_anuales.csv):
  - ganancia_anual_real_pct: promedio geométrico, (∏(1+r))^(1/n) - 1. Es
    "cuánto creció tu dinero cada año en promedio". No se usa el promedio
    simple porque exagera: +100 % y luego -50 % da +25 % de promedio simple,
    pero en realidad quedaste igual (0 %).
  - valor_final_10000: lo que tendrías hoy si hubieras invertido $10,000 el
    primer año, ya descontando la inflación.
  - cetes_anual_real_pct: lo que habría dado CETES 28 en los mismos años.
  - ventaja_vs_cetes_pct: ganancia anual real menos la de CETES en los
    mismos años. Positiva = terminaste con más dinero que en CETES.
  - diferencia_promedio_vs_cetes_pct, anios_gano_a_cetes.
  - pct_anios_con_perdida, peor_anio_pct y mejor_anio_pct: se conservan como dato
    de cada año (la ficha del tablero los usa), pero ya no deciden nada.

Medidas por MES (rendimientos_mensuales.csv), llevadas a un año:
  - volatilidad_pct: desviación estándar de los rendimientos reales mensuales
    × √12, "qué tanto sube y baja". Ojo: los meses muy buenos también la suben.
    Se multiplica por √12 porque así se pasa la variación de un mes a la de un
    año (si cada mes sube o baja 5 %, en un año es 5 × √12 = 17.3 %).
  - riesgo_perdida_pct: riesgo de pérdida (semidesviación contra 0) × √12. Solo
    cuentan los meses con pérdida; los meses con ganancia cuentan como 0:
        raíz( suma(pérdida²) / (meses - 1) ) × √12
    Es "qué tan fuerte cae en sus meses malos". Las subidas no lo aumentan.
  - caida_maxima_pct: lo más que llegó a perder desde su punto más alto, con el
    valor acumulado MES A MES (por años, Bimbo daba -37.3 %; por meses, -55.5 %).
  - pct_meses_con_perdida, peor_mes_pct / peor_mes, mejor_mes_pct / mejor_mes.
  - meses_historia: siempre 12 × anios_historia (solo hay años completos).

Medidas que mezclan las dos:
  - riesgo_perdida_usado_pct: el riesgo de pérdida con el que se ordena el
    Top 1 y se pinta el semáforo. Con 120 meses (10 años) o más es el mismo. Con
    menos, se mezcla con el riesgo de pérdida típico (la mediana de todas),
    porque con poca historia no se sabe bien cuánto puede perder:
        usado = (m × propio + (120 - m) × típico) / 120,  m = mínimo(meses, 120)
    Es la misma regla de antes (10 años = 120 meses). Ejemplo, Constellation, con
    36 meses: (36 × 21.3 + 84 × típico) / 120.
  - ganancia_por_riesgo: ventaja_vs_cetes_pct / riesgo_perdida_usado_pct,
    "por cada punto de riesgo de pérdida, cuánto ganas de más que en CETES".
    Es una variante del índice de Sortino: el riesgo de pérdida se mide
    contra 0 (perder dinero) y no contra CETES, para que los otros plazos de
    CETES, casi iguales a CETES 28, no den un valor disparado por dividir
    entre casi cero. CETES 28 da 0 por ser la referencia. Se calcula en
    agregar_riesgo_usado(), porque necesita la mediana de todas.
"""
import numpy as np
import pandas as pd

from herramientas import MESES_CONFIANZA, MESES_POR_ANIO, MONTO_INICIAL

# Columnas que describen a la inversión y se copian tal cual.
DESCRIPCION = ["clave", "inversion", "categoria", "tipo", "pais", "sector", "indice", "moneda"]
# Orden de las columnas de metricas_inversiones.csv.
ORDEN = DESCRIPCION + [
    "anios_historia", "meses_historia", "primer_anio", "ultimo_anio", "tiene_huecos",
    "ganancia_anual_real_pct", "valor_final_10000",
    "volatilidad_pct", "riesgo_perdida_pct", "caida_maxima_pct",
    "pct_meses_con_perdida", "peor_mes_pct", "peor_mes", "mejor_mes_pct", "mejor_mes",
    "pct_anios_con_perdida", "peor_anio_pct", "peor_anio", "mejor_anio_pct", "mejor_anio",
    "cetes_anual_real_pct", "ventaja_vs_cetes_pct", "diferencia_promedio_vs_cetes_pct",
    "anios_gano_a_cetes",
]
RAIZ_12 = np.sqrt(MESES_POR_ANIO)


def promedio_geometrico(rendimientos_pct):
    """Ganancia promedio (%) por periodo de una serie de rendimientos en %.

    Ejemplo: +100 % y luego −50 % -> (2 × 0.5)^(1/2) − 1 = 0 % (el dinero quedó igual).
    Necesita al menos un rendimiento y ninguno menor a −100 % (no se puede perder más de
    lo invertido); si no, se detiene con un mensaje claro (fallo temprano, 28/11/2026).
    """
    factores = 1 + np.asarray(rendimientos_pct, dtype=float) / 100
    if factores.size == 0:
        raise ValueError("promedio_geometrico necesita al menos un rendimiento.")
    if (factores < 0).any():
        raise ValueError("promedio_geometrico: hay un rendimiento menor a -100 %, que no es posible.")
    return (np.prod(factores) ** (1 / len(factores)) - 1) * 100


def riesgo_de_perdida(rendimientos_pct):
    """Riesgo de pérdida (%) de un periodo: semidesviación contra 0.

    Ejemplo: +20, -10, +5 y -20 -> raíz((10² + 20²) / 3) = 12.91 %.
    Con rendimientos mensuales, se multiplica por √12 para llevarlo a un año.
    """
    r = np.asarray(rendimientos_pct)
    if len(r) < 2:
        return np.nan
    perdidas = np.minimum(r, 0)
    return np.sqrt((perdidas ** 2).sum() / (len(r) - 1))


def caida_maxima(rendimientos_pct):
    """Mayor caída (%) desde un punto alto, partiendo de un valor inicial de 1."""
    valor = np.concatenate([[1.0], np.cumprod(1 + np.asarray(rendimientos_pct) / 100)])
    return (valor / np.maximum.accumulate(valor) - 1).min() * 100


def medidas_de(serie):
    """Medidas por AÑO de una inversión. serie: sus filas anuales ordenadas por año."""
    real = serie["rendimiento_real_pct"].to_numpy()
    cetes_real = ((1 + serie["cetes_28_pct"] / 100) / (1 + serie["inflacion_pct"] / 100) - 1) * 100
    anios = serie["anio"].to_numpy()
    ganancia = promedio_geometrico(real)
    cetes = promedio_geometrico(cetes_real)
    return pd.Series({
        "anios_historia": len(real),
        "primer_anio": anios.min(),
        "ultimo_anio": anios.max(),
        "tiene_huecos": bool(anios.max() - anios.min() + 1 != len(anios)),
        "ganancia_anual_real_pct": ganancia,
        "valor_final_10000": MONTO_INICIAL * np.prod(1 + real / 100),
        "pct_anios_con_perdida": (real < 0).mean() * 100,
        "peor_anio_pct": real.min(),
        "peor_anio": anios[real.argmin()],
        "mejor_anio_pct": real.max(),
        "mejor_anio": anios[real.argmax()],
        "cetes_anual_real_pct": cetes,
        "ventaja_vs_cetes_pct": ganancia - cetes,
        "diferencia_promedio_vs_cetes_pct": serie["diferencia_vs_cetes_pct"].mean(),
        "anios_gano_a_cetes": int((serie["diferencia_vs_cetes_pct"] > 0).sum()),
    })


def medidas_mensuales_de(serie):
    """Medidas por MES de una inversión (riesgo). serie: sus filas mensuales ordenadas por mes."""
    real = serie["rendimiento_real_pct"].to_numpy()
    meses = serie["mes"].to_numpy()
    return pd.Series({
        "meses_historia": len(real),
        "volatilidad_pct": real.std(ddof=1) * RAIZ_12 if len(real) > 1 else np.nan,
        "riesgo_perdida_pct": riesgo_de_perdida(real) * RAIZ_12,
        "caida_maxima_pct": caida_maxima(real),
        "pct_meses_con_perdida": (real < 0).mean() * 100,
        "peor_mes_pct": real.min(),
        "peor_mes": meses[real.argmin()],
        "mejor_mes_pct": real.max(),
        "mejor_mes": meses[real.argmax()],
    })


def agregar_riesgo_usado(metricas):
    """Agrega riesgo_perdida_usado_pct y ganancia_por_riesgo. Devuelve (métricas, típico).

    El riesgo de pérdida típico es la mediana del riesgo de pérdida de todas
    las inversiones. Las de menos de 120 meses (10 años) mezclan el suyo con el
    típico (ver el docstring del módulo); las demás usan el suyo tal cual.
    """
    tipico = metricas["riesgo_perdida_pct"].median()
    meses = metricas["meses_historia"].clip(upper=MESES_CONFIANZA)
    usado = (meses * metricas["riesgo_perdida_pct"]
             + (MESES_CONFIANZA - meses) * tipico) / MESES_CONFIANZA
    metricas = metricas.assign(riesgo_perdida_usado_pct=usado)
    metricas["ganancia_por_riesgo"] = np.where(
        usado > 0, metricas["ventaja_vs_cetes_pct"] / usado, np.nan)
    return metricas, tipico


def calcular_metricas(tabla, mensual):
    """Una fila de medidas por inversión: la ganancia con la tabla anual y el riesgo con la mensual.

    Devuelve (métricas, riesgo de pérdida típico).
    """
    tabla = tabla.sort_values(["clave", "anio"])
    por_anio = tabla.groupby("clave").apply(medidas_de, include_groups=False).reset_index()
    mensual = mensual.sort_values(["clave", "mes"])
    por_mes = (mensual.groupby("clave")[["mes", "rendimiento_real_pct"]]
               .apply(medidas_mensuales_de).reset_index())
    descripcion = tabla[DESCRIPCION].drop_duplicates("clave")
    metricas = descripcion.merge(por_anio, on="clave").merge(por_mes, on="clave", how="left")
    for columna in ["anios_historia", "meses_historia", "primer_anio", "ultimo_anio",
                    "peor_anio", "mejor_anio", "anios_gano_a_cetes"]:
        metricas[columna] = metricas[columna].astype(int)
    return agregar_riesgo_usado(metricas[ORDEN])


def crecimiento(tabla):
    """Valor año por año de $10,000 invertidos en cada inversión (sin inflación).

    Incluye el año de partida (un año antes del primer rendimiento) con el
    valor inicial, para que la gráfica arranque en $10,000.
    """
    partes = []
    for clave, serie in tabla.sort_values("anio").groupby("clave"):
        valores = MONTO_INICIAL * np.cumprod(1 + serie["rendimiento_real_pct"].to_numpy() / 100)
        partes.append(pd.DataFrame({
            "clave": clave,
            "inversion": serie["inversion"].iloc[0],
            "categoria": serie["categoria"].iloc[0],
            "anio": np.concatenate([[serie["anio"].iloc[0] - 1], serie["anio"].to_numpy()]),
            "valor_real": np.concatenate([[MONTO_INICIAL], valores]).round(2),
        }))
    return pd.concat(partes, ignore_index=True)
