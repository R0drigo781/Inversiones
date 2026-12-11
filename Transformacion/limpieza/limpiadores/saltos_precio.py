"""
Corrección de saltos falsos en los precios mensuales de Yahoo Finance.

El problema
-----------
En algunas empresas (casi todas de la bolsa de Londres) Yahoo mezcla dos
escalas de precio en la misma serie:
  - Peniques y libras: 100 peniques = 1 libra. Unos meses vienen en libras
    y los demás en peniques, así que el precio parece dividirse entre 100.
  - Divisiones de acciones mal ajustadas: cuando una empresa cambia 1 acción
    por 5 (o por 10), Yahoo ajusta casi todos los meses, pero deja algunos
    con el precio viejo, que parece 5 o 10 veces más caro.
Como la ganancia anual se calcula diciembre contra diciembre, un diciembre
en la escala equivocada inventa ganancias o pérdidas enormes (por ejemplo,
3i aparecía con +17,894 % en 2024).

Cómo se distingue un error de un movimiento real
------------------------------------------------
Un mes es un "salto" si el precio se multiplica o se divide por 3 o más.
  1. Si dentro de los siguientes 24 meses aparece el salto contrario de
     tamaño parecido (el precio regresa a su escala) y la pareja mide en
     promedio 3.5 veces o más, los dos son errores de escala. Una caída
     real, como la de AIG en 2008, no regresa así. Las parejas reales que
     se encontraron (AIG en 2009 y Equinix en 2001, crisis reales) miden
     3.0 a 3.2 veces; las de error, de 3.6 a 139 veces.
  2. Si un salto de 8 veces o más nunca regresa, es un cambio de escala al
     inicio de la serie (ninguna empresa grande multiplica su precio por 8
     en un mes). No se puede saber qué tramo está bien, así que se usa solo
     el tramo posterior, que es el que Yahoo ajusta con el precio actual.

Cómo se corrige
---------------
  - En cada salto de error se quita el factor típico más cercano (2, 3, 4,
    5, 10, 20, 25, 50 o 100). Lo que sobra se conserva porque es el
    movimiento real de ese mes. Cada empresa usa el mismo factor en todas
    sus parejas parecidas (el más común), porque su error siempre tiene la
    misma causa.
  - La serie se reconstruye hacia atrás desde el precio más reciente, que es
    la escala correcta de Yahoo.
  - Si después de corregir un diciembre su precio sigue sin cuadrar con el
    mes anterior y el siguiente (más de 15 % de diferencia), no es
    confiable: se excluyen los años que dependen de ese diciembre en lugar
    de inventar un precio.

Todo queda anotado en el reporte y en data/limpio/generales/correcciones_precios.csv.
"""
from collections import Counter

import numpy as np
import pandas as pd

# Un mes cuyo precio se multiplica o se divide por 3 o más es un salto.
UMBRAL_SALTO = 3
# Un salto de 8 veces o más sin regreso se considera cambio de escala.
UMBRAL_EXTREMO = 8
# El salto de regreso debe deshacer al de ida con un margen de ±50 %.
TOLERANCIA_REGRESO = 1.5
# Tamaño promedio mínimo de una pareja ida-regreso para considerarla error.
MAGNITUD_MINIMA_PAREJA = 3.5
# Meses en los que se busca el salto de regreso.
VENTANA_REGRESO = 24
# Factores típicos de error: divisiones de acciones y peniques contra libras.
FACTORES_TIPICOS = np.array([2, 3, 4, 5, 10, 20, 25, 50, 100])
# Diferencia máxima de un diciembre corregido contra sus meses vecinos.
LIMITE_DICIEMBRE = 0.15


def buscar_saltos(precios):
    """Clasifica los saltos de una serie de precios ordenada por fecha.

    Devuelve (diccionario posición -> tamaño de su pareja para los saltos
    que regresan, posiciones con salto extremo sin regreso). La posición i
    es el salto entre el mes i-1 y el mes i.
    """
    cambio = np.log(precios[1:] / precios[:-1])  # cambio logarítmico por mes
    saltos = np.flatnonzero(np.abs(cambio) >= np.log(UMBRAL_SALTO))

    con_regreso = {}
    for k, i in enumerate(saltos):
        for j in saltos[k + 1:]:
            if j - i > VENTANA_REGRESO:
                break
            sentido_contrario = np.sign(cambio[i]) != np.sign(cambio[j])
            se_deshace = abs(cambio[i] + cambio[j]) < np.log(TOLERANCIA_REGRESO)
            tamano = np.exp((abs(cambio[i]) + abs(cambio[j])) / 2)  # promedio geométrico
            if sentido_contrario and se_deshace and tamano >= MAGNITUD_MINIMA_PAREJA:
                con_regreso.setdefault(i, tamano)
                con_regreso.setdefault(j, tamano)
                break

    extremos = [i for i in saltos
                if i not in con_regreso and abs(cambio[i]) >= np.log(UMBRAL_EXTREMO)]
    # +1 porque cambio[i] corresponde al precio de la posición i + 1
    return ({p + 1: t for p, t in con_regreso.items()}, [p + 1 for p in extremos])


def factores_de_empresa(tamanos):
    """Asigna a cada salto el factor típico, igual para toda la empresa.

    tamanos: diccionario posición -> tamaño de su pareja. Primero se busca
    el factor típico de cada salto; luego, los saltos cuyo tamaño queda a
    menos de 35 % del factor más común de la empresa usan ese factor (así
    SMT queda siempre en ×5 aunque una pareja mida 4.35 por el movimiento
    real del mes).
    """
    factores = {p: factor_tipico(t) for p, t in tamanos.items()}
    if not factores:
        return factores
    comun = Counter(factores.values()).most_common(1)[0][0]
    for p, t in tamanos.items():
        if abs(np.log(t / comun)) < np.log(1.35):
            factores[p] = comun
    return factores


def factor_tipico(veces):
    """Devuelve el factor típico (2, 4, 5, 10, 100...) más parecido a `veces`."""
    distancia = np.abs(np.log(FACTORES_TIPICOS) - np.log(veces))
    return int(FACTORES_TIPICOS[distancia.argmin()])


def corregir_serie(serie):
    """Corrige los saltos de escala de una empresa.

    serie: DataFrame de una sola clave con columnas fecha y precio, ordenado.
    Devuelve (serie corregida, detalle de cambios, meses recortados,
    años no confiables).
    """
    serie = serie.reset_index(drop=True)
    con_regreso, extremos = buscar_saltos(serie["precio"].to_numpy())

    # 1. Salto extremo sin regreso: se conserva solo el tramo posterior.
    recortados = pd.DataFrame(columns=serie.columns)
    if extremos:
        inicio = extremos[-1]
        recortados = serie.iloc[:inicio]
        serie = serie.iloc[inicio:].reset_index(drop=True)
        con_regreso = {p - inicio: t for p, t in con_regreso.items() if p > inicio}

    original = serie["precio"].to_numpy()
    if not con_regreso:
        return serie, pd.DataFrame(), recortados, []

    # 2. En cada salto de error se quita el factor típico; el resto es real.
    cambio = np.log(original[1:] / original[:-1])
    for p, factor in factores_de_empresa(con_regreso).items():
        cambio[p - 1] -= np.sign(cambio[p - 1]) * np.log(factor)

    # 3. Se reconstruye hacia atrás desde el precio más reciente.
    corregido = np.empty_like(original)
    corregido[-1] = original[-1]
    for t in range(len(original) - 1, 0, -1):
        corregido[t - 1] = corregido[t] / np.exp(cambio[t - 1])

    serie = serie.assign(precio=corregido)
    proporcion = original / corregido
    cambiados = ~np.isclose(proporcion, 1, rtol=0.01)
    detalle = pd.DataFrame({
        "clave": serie["clave"][cambiados],
        "fecha": serie["fecha"][cambiados].dt.strftime("%Y-%m"),
        "precio_original": original[cambiados].round(4),
        "precio_corregido": corregido[cambiados].round(4),
        "veces": proporcion[cambiados].round(4),
    })

    # 4. Diciembres junto a un salto que siguen sin cuadrar con sus vecinos.
    no_confiables = []
    for p in sorted({q for s in con_regreso for q in (s - 1, s)}):
        if 0 < p < len(serie) - 1 and serie["fecha"][p].month == 12:
            vecinos = np.sqrt(corregido[p - 1] * corregido[p + 1])
            if abs(corregido[p] / vecinos - 1) > LIMITE_DICIEMBRE:
                anio = serie["fecha"][p].year
                no_confiables += [anio, anio + 1]
    return serie, detalle, recortados, sorted(set(no_confiables))


def corregir_saltos(mensual):
    """Aplica corregir_serie a cada empresa que tenga algún salto.

    mensual: precios mensuales con clave, fecha y precio.
    Devuelve (precios corregidos, detalle de meses corregidos, meses
    recortados como lista "clave AAAA-MM", años no confiables como lista de
    (clave, año), resumen por empresa).
    """
    mensual = mensual.sort_values(["clave", "fecha"]).reset_index(drop=True)
    veces = mensual.groupby("clave")["precio"].transform(lambda p: p / p.shift())
    con_salto = set(mensual.loc[(veces >= UMBRAL_SALTO) | (veces <= 1 / UMBRAL_SALTO), "clave"])

    partes, detalles, recortes, anios_malos, resumen = [], [], [], [], []
    for clave, serie in mensual.groupby("clave", sort=False):
        if clave not in con_salto:
            partes.append(serie)
            continue
        nueva, detalle, recortados, malos = corregir_serie(serie)
        partes.append(nueva)
        if detalle.empty and recortados.empty:
            continue  # solo tenía movimientos reales (por ejemplo, AIG en 2008)
        detalles.append(detalle)
        recortes += [f"{clave} {f:%Y-%m}" for f in recortados["fecha"]]
        anios_malos += [(clave, a) for a in malos]
        factores = sorted({factor_tipico(max(v, 1 / v)) for v in detalle.get("veces", [])})
        resumen.append({
            "clave": clave,
            "meses_corregidos": len(detalle),
            "factores": ", ".join(f"×{f}" for f in factores) or "-",
            "meses_recortados": len(recortados),
            "recorte_hasta": (f"{recortados['fecha'].iloc[-1]:%Y-%m}"
                              if not recortados.empty else "-"),
            "anios_no_confiables": ", ".join(map(str, malos)) or "-",
        })

    corregido = pd.concat(partes, ignore_index=True)
    detalle = (pd.concat(detalles, ignore_index=True) if detalles
               else pd.DataFrame(columns=["clave", "fecha", "precio_original",
                                          "precio_corregido", "veces"]))
    return corregido, detalle, recortes, anios_malos, resumen
