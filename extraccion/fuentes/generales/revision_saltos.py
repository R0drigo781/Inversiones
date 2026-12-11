"""
Aviso de saltos de precio sospechosos en los datos de Yahoo Finance.

Solo AVISA, no cambia nada: la extracción guarda los datos tal como los da
la fuente y la corrección se hace en la limpieza
(Transformacion/limpieza/limpiadores/saltos_precio.py), donde queda la evidencia.

Usa la misma regla que la limpieza, simplificada: un mes es sospechoso si
el precio se multiplica o se divide por 3.5 o más y dentro de los 24 meses
siguientes regresa a su nivel, o si salta 8 veces o más. Las caídas reales,
como la de AIG en 2008, no regresan así.
"""
import numpy as np
import pandas as pd

UMBRAL_SALTO = 3.5
UMBRAL_EXTREMO = 8
TOLERANCIA_REGRESO = 1.5
VENTANA_REGRESO = 24


def tiene_saltos(precios):
    """True si la serie (ordenada por fecha) tiene algún salto de escala sospechoso."""
    cambio = np.log(precios[1:] / precios[:-1])
    if (np.abs(cambio) >= np.log(UMBRAL_EXTREMO)).any():
        return True
    saltos = np.flatnonzero(np.abs(cambio) >= np.log(UMBRAL_SALTO))
    for k, i in enumerate(saltos):
        for j in saltos[k + 1:]:
            if j - i > VENTANA_REGRESO:
                break
            if (np.sign(cambio[i]) != np.sign(cambio[j])
                    and abs(cambio[i] + cambio[j]) < np.log(TOLERANCIA_REGRESO)):
                return True
    return False


def revisar_saltos(df):
    """Devuelve la lista de tickers con saltos de escala sospechosos.

    df: datos crudos de Yahoo (ticker, fecha, precio_ajustado), como texto.
    """
    if df is None or df.empty:
        return []
    precios = df[["ticker", "fecha"]].assign(
        precio=pd.to_numeric(df["precio_ajustado"], errors="coerce"))
    precios = precios[precios["precio"] > 0].sort_values(["ticker", "fecha"])
    return sorted(t for t, serie in precios.groupby("ticker")
                  if len(serie) > 1 and tiene_saltos(serie["precio"].to_numpy()))
