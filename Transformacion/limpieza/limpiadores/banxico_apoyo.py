"""Limpieza del tipo de cambio y del INPC (data/crudo/apoyo/banxico_apoyo.csv)."""
import pandas as pd

from herramientas import (ANIO_FIN, ANIO_INICIO, DatosFaltantes, a_numero,
                          aviso, filas_finales, guardar, leer_crudo,
                          marcar_nulos, nota, quitar_duplicados, quitar_nulos)

FUENTE = "Banxico: dólar e inflación"


def limpiar_apoyo():
    """Separa el dólar y el INPC, los limpia y calcula sus cambios anuales.

    Guarda:
      - data/limpio/apoyo/tipo_cambio_diario.csv: fecha y pesos por dólar.
      - data/limpio/apoyo/inpc_mensual.csv: mes e índice de precios.
      - data/limpio/apoyo/indicadores_anuales.csv: dólar al cierre de cada año, cuánto
        subió o bajó el dólar y la inflación anual.
      - data/limpio/apoyo/indicadores_mensuales.csv (26/11/2026): lo mismo para cada mes.
    Devuelve (indicadores anuales, indicadores mensuales).
    """
    df = leer_crudo("banxico_apoyo", FUENTE, ["serie", "fecha", "valor"])
    df = marcar_nulos(df, ["serie", "fecha", "valor"])
    df = quitar_duplicados(df, ["serie", "fecha"], FUENTE, "dólar e INPC")
    df["fecha"] = pd.to_datetime(df["fecha"], format="%d/%m/%Y", errors="coerce")
    df["valor"] = a_numero(df["valor"], "dólar e INPC", FUENTE)
    df = quitar_nulos(df, ["fecha", "valor"], FUENTE, "dólar e INPC")

    dolar = (df[df["serie"] == "tipo_cambio_fix"][["fecha", "valor"]]
             .rename(columns={"valor": "pesos_por_dolar"})
             .sort_values("fecha").reset_index(drop=True))
    inpc = (df[df["serie"] == "inpc"][["fecha", "valor"]]
            .rename(columns={"valor": "inpc"})
            .sort_values("fecha").reset_index(drop=True))
    if dolar.empty or inpc.empty:
        raise DatosFaltantes("Falta el tipo de cambio o el INPC en banxico_apoyo.csv.")
    inpc["mes"] = inpc["fecha"].dt.strftime("%Y-%m")
    inpc = inpc[["mes", "inpc"]]
    print(f"   Dólar: {len(dolar)} días. INPC: {len(inpc)} meses.")
    guardar(dolar, "tipo_cambio_diario", FUENTE)
    guardar(inpc, "inpc_mensual", FUENTE)

    # Dólar al cierre: último dato publicado de cada año.
    cierre = dolar.groupby(dolar["fecha"].dt.year)["pesos_por_dolar"].last()
    # INPC de diciembre de cada año.
    diciembre = inpc[inpc["mes"].str.endswith("-12")]
    diciembre = diciembre.set_index(diciembre["mes"].str[:4].astype(int))["inpc"]

    anual = pd.DataFrame({"tipo_cambio_cierre": cierre, "inpc_diciembre": diciembre})
    anual["variacion_dolar_pct"] = anual["tipo_cambio_cierre"].pct_change(fill_method=None) * 100
    anual["inflacion_pct"] = anual["inpc_diciembre"].pct_change(fill_method=None) * 100
    anual = anual.rename_axis("anio").reset_index()
    anual = anual[anual["anio"].between(ANIO_INICIO, ANIO_FIN)].reset_index(drop=True)
    nota(FUENTE, "Variación del dólar = último dato de cada año contra el último "
                 "dato del año anterior. Inflación = INPC de diciembre contra "
                 "diciembre del año anterior.")
    nota(FUENTE, "El INPC lo calcula el INEGI y Banxico lo publica en su sistema de datos.")

    faltan = sorted(set(range(ANIO_INICIO, ANIO_FIN + 1)) - set(anual["anio"]))
    if faltan or anual.isna().any().any():
        aviso(f"indicadores incompletos. Años faltantes: {faltan}")
    guardar(anual, "indicadores_anuales", FUENTE)

    # Lo mismo para cada mes (26/11/2026, análisis mensual): dólar = último dato de
    # cada mes; inflación = INPC del mes contra el del mes anterior. Juntar los 12
    # meses de un año da exactamente la variación y la inflación de ese año.
    todos = pd.period_range("2000-01", f"{ANIO_FIN}-12", freq="M").strftime("%Y-%m")
    cierre_mes = dolar.groupby(dolar["fecha"].dt.strftime("%Y-%m"))["pesos_por_dolar"].last()
    mensual = pd.DataFrame({"tipo_cambio_cierre": cierre_mes.reindex(todos),
                            "inpc": inpc.set_index("mes")["inpc"].reindex(todos)})
    mensual["variacion_dolar_pct"] = mensual["tipo_cambio_cierre"].pct_change(fill_method=None) * 100
    mensual["inflacion_pct"] = mensual["inpc"].pct_change(fill_method=None) * 100
    mensual = mensual.rename_axis("mes").reset_index()
    mensual = mensual[mensual["mes"].str[:4].astype(int).between(ANIO_INICIO, ANIO_FIN)]
    mensual = mensual[["mes", "tipo_cambio_cierre", "variacion_dolar_pct", "inpc",
                       "inflacion_pct"]].reset_index(drop=True)
    if mensual.isna().any().any():
        aviso(f"indicadores mensuales incompletos: "
              f"{mensual.loc[mensual.isna().any(axis=1), 'mes'].tolist()[:12]}")
    nota(FUENTE, "Por mes (análisis mensual): variación del dólar = último dato del mes "
                 "contra el del mes anterior; inflación = INPC del mes contra el del mes "
                 "anterior. Juntar los 12 meses da la variación y la inflación del año.")
    guardar(mensual, "indicadores_mensuales", FUENTE)
    filas_finales(FUENTE, len(dolar) + len(inpc))
    return anual, mensual
