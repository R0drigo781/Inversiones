"""Limpieza de las tasas de CETES (data/crudo/seguras/banxico_cetes.csv).

Banxico publica la tasa de cada subasta como tasa anual SIMPLE en base 360:
un CETE a 28 días con tasa de 10 % paga 10 % × 28/360 = 0.78 % en esos 28 días.
Quien invierte en CETES reinvierte al vencer, así que el interés se acumula
(interés compuesto). Por eso cada tasa se convierte a TASA EFECTIVA ANUAL:

    tasa efectiva = (1 + tasa × plazo/360) ^ (365/plazo) − 1

  - 360: convención con la que Banxico publica la tasa de CETES.
  - 365/plazo: cuántas veces se reinvierte en un año calendario.
Ejemplo, CETES 28 en 2024: promedio de tasas 10.72 % -> efectiva 11.43 %.
El CETE a 364 días casi no cambia porque solo se reinvierte una vez al año.
"""
import pandas as pd

from herramientas import (ANIO_FIN, ANIO_INICIO, DatosFaltantes, a_numero,
                          aviso, excluir, filas_finales, guardar, leer_crudo,
                          marcar_nulos, nota, quitar_duplicados, quitar_nulos)

FUENTE = "Banxico: CETES"
# Nombre de la serie en el CSV crudo -> plazo en días
PLAZOS = {"cetes_28": 28, "cetes_91": 91, "cetes_182": 182, "cetes_364": 364}
BASE_TASA = 360   # días del año con que Banxico expresa la tasa simple
DIAS_ANIO = 365   # año calendario para la tasa efectiva


def tasa_efectiva(tasa_pct, plazo_dias):
    """Convierte una tasa anual simple (base 360) en tasa efectiva anual, en %.

    Ejemplo: 10 % a 28 días -> (1 + 0.10 × 28/360) ^ (365/28) − 1 = 10.63 %.
    """
    return ((1 + tasa_pct / 100 * plazo_dias / BASE_TASA)
            ** (DIAS_ANIO / plazo_dias) - 1) * 100


def limpiar_cetes():
    """Limpia las tasas semanales de CETES y devuelve su rendimiento anual y mensual.

    Guarda data/limpio/seguras/cetes_semanal.csv con fecha, plazo, la tasa
    publicada por Banxico y su tasa efectiva anual (interés compuesto).
    El rendimiento anual de cada plazo es el promedio de las tasas efectivas
    de las subastas de ese año. El de cada mes (26/11/2026) es la tasa efectiva
    promedio de las subastas del mes llevada a un mes: (1 + tasa)^(1/12) − 1.
    Devuelve (anual, mensual).

    Series: una serie que no es de los 4 plazos se omite y se anota en el
    reporte (no estorba). Si falta alguno de los 4 plazos, el programa se
    detiene, porque CETES 28 es la referencia de todo el análisis.
    """
    df = leer_crudo("banxico_cetes", FUENTE, ["serie", "fecha", "valor"])
    df = marcar_nulos(df, ["serie", "fecha", "valor"])
    df = quitar_duplicados(df, ["serie", "fecha"], FUENTE, "CETES")

    desconocidas = df["serie"].notna() & ~df["serie"].isin(PLAZOS)
    excluir(FUENTE, "filas de series que no son uno de los 4 plazos de CETES (serie y fecha)",
            df.loc[desconocidas, "serie"] + " " + df.loc[desconocidas, "fecha"].astype(str))
    df = df[~desconocidas].copy()
    faltan = sorted(set(PLAZOS) - set(df["serie"].dropna()))
    if faltan:
        raise DatosFaltantes(f"Faltan series de CETES en el archivo crudo: {faltan}. "
                             "Vuelve a correr la extracción.")

    df["fecha"] = pd.to_datetime(df["fecha"], format="%d/%m/%Y", errors="coerce")
    df["plazo_dias"] = df["serie"].map(PLAZOS)
    df["tasa_anual_pct"] = a_numero(df["valor"], "tasas de CETES", FUENTE)
    df = quitar_nulos(df, ["fecha", "tasa_anual_pct"], FUENTE, "tasas de CETES")
    nota(FUENTE, "Las filas sin valor eran semanas marcadas \"N/E\": ese plazo no "
                 "se subastó esa semana (el de 182 días era quincenal hasta 2003 y "
                 "el de 364 días cada cuatro semanas hasta 2020).")

    df["tasa_efectiva_pct"] = tasa_efectiva(df["tasa_anual_pct"], df["plazo_dias"])
    limpio = (df[["fecha", "plazo_dias", "tasa_anual_pct", "tasa_efectiva_pct"]]
              .sort_values(["plazo_dias", "fecha"]).reset_index(drop=True))
    guardar(limpio, "cetes_semanal", FUENTE)

    limpio["anio"] = limpio["fecha"].dt.year
    fuera = ~limpio["anio"].between(ANIO_INICIO, ANIO_FIN)
    excluir(FUENTE, f"subastas fuera del periodo {ANIO_INICIO}-{ANIO_FIN} "
                    "(el año 2000 solo era punto de partida)",
            limpio.loc[fuera, "fecha"].dt.strftime("%Y-%m-%d"))
    anual = (limpio[~fuera].groupby(["anio", "plazo_dias"])["tasa_efectiva_pct"]
             .mean().rename("rendimiento_pct").reset_index())
    nota(FUENTE, "Banxico publica tasas anuales simples en base 360. Como al vencer "
                 "se reinvierte, cada tasa se convirtió a tasa efectiva anual (interés "
                 "compuesto): (1 + tasa × plazo/360)^(365/plazo) − 1. Ejemplo, CETES 28 "
                 "en 2024: promedio de tasas publicadas 10.72 % -> efectiva 11.43 %.")
    nota(FUENTE, "Rendimiento anual de cada plazo = promedio de las tasas efectivas "
                 "de las subastas del año.")
    filas_finales(FUENTE, len(limpio))
    for plazo, grupo in anual.groupby("plazo_dias"):
        print(f"   CETES a {plazo} días: {len(grupo)} años, promedio anual de "
              f"{grupo['rendimiento_pct'].min():.2f}% a {grupo['rendimiento_pct'].max():.2f}%.")

    # Rendimiento de cada mes (26/11/2026, análisis mensual): la tasa efectiva anual
    # promedio de las subastas del mes, llevada a un mes con interés compuesto.
    # El rendimiento ANUAL de CETES no cambia (sigue siendo el promedio del año).
    dentro = limpio[~fuera].assign(mes=limpio.loc[~fuera, "fecha"].dt.strftime("%Y-%m"))
    mensual = (dentro.groupby(["anio", "mes", "plazo_dias"])["tasa_efectiva_pct"]
               .mean().reset_index())
    mensual["rendimiento_pct"] = ((1 + mensual["tasa_efectiva_pct"] / 100) ** (1 / 12) - 1) * 100
    meses = mensual.groupby(["plazo_dias", "anio"]).size()
    if (meses != 12).any():
        aviso(f"CETES sin subasta en algún mes (plazo y año): {meses[meses != 12].to_dict()}")
    ejemplo = mensual[(mensual["plazo_dias"] == 28) & (mensual["mes"] == "2024-01")]
    if len(ejemplo):
        tasa, rend = ejemplo.iloc[0][["tasa_efectiva_pct", "rendimiento_pct"]]
        nota(FUENTE, "Rendimiento de cada mes (análisis mensual) = (1 + tasa efectiva promedio "
                     "de las subastas del mes)^(1/12) − 1. Ejemplo, CETES 28 en enero de 2024: "
                     f"{tasa:.2f} % al año -> {rend:.4f} % en el mes. El rendimiento anual no "
                     "cambia: sigue siendo el promedio de las tasas efectivas del año; juntar "
                     "los 12 meses da casi lo mismo (menos de 0.05 puntos de diferencia).")
    return anual, mensual[["anio", "mes", "plazo_dias", "rendimiento_pct"]]
