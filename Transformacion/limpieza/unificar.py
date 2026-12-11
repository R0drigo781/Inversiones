"""
Une todas las fuentes en las tablas de rendimientos en pesos: por mes y por año.

Genera en data/limpio/:
  - rendimientos_mensuales.csv (raíz, desde el 26/11/2026): una fila por mes e
    inversión, de 2001-01 al último año completo. Solo trae los meses de los años
    que están en la tabla anual, así que cada año tiene sus 12 meses. Sin las
    columnas descriptivas (nombre, país, sector, índice): están en la tabla anual,
    con la misma clave. Con ella el análisis mide el riesgo mes a mes.
  - rendimientos_anuales.csv (raíz): una fila por año e inversión. Desde el
    26/11/2026 el rendimiento de cada año se obtiene JUNTANDO SUS 12 MESES
    ((1 + r1) × … × (1 + r12) − 1), salvo CETES, que sigue con el promedio de las
    tasas de sus subastas del año (es la referencia de todo y así no cambia).
    Con precios, juntar los 12 meses da exactamente diciembre contra diciembre.
  - apoyo/empresas.csv: catálogo de empresas.
  - generales/precios_mensuales_limpios.csv: precios mensuales de empresas, índices,
    bitcoin, S&P 500 y oro, ya corregidos. Por las condiciones de Yahoo, ni ellos ni
    la tabla mensual se suben a MongoDB Atlas.
  - generales/comparacion_damodaran.csv: cada año, los 12 meses juntos del S&P 500,
    el oro, el T-Bill y los dos bonos contra el dato anual de Damodaran.

Fórmulas (las mismas por mes y por año):
  - rendimiento_pesos = (1 + rendimiento_original) * (1 + variacion_moneda) - 1
    (para inversiones en pesos, variacion_moneda = 0)
  - rendimiento_real = (1 + rendimiento_pesos) / (1 + inflacion) - 1
  - diferencia_vs_cetes = rendimiento_pesos - cetes_28 (solo en la tabla anual)

Comprobaciones (se anotan en el reporte):
  - Los 12 meses juntos, ya sin inflación, dan el año: a lo más 0.01 puntos de
    diferencia (CETES, 0.05, porque su año es el promedio de las subastas).
  - Contra Damodaran, el promedio de las diferencias de cada inversión debe quedar a
    menos de 2 puntos. Si no, solo se avisa: Damodaran solo sirve para comprobar.

Lo que entregan los limpiadores llega junto, con nombre, en FuentesLimpias (28/11/2026;
antes eran 18 parámetros por posición y dos se podían cambiar de lugar sin que nadie
lo notara).
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from herramientas import (ANIO_FIN, ANIO_INICIO, aviso, excluir, filas_finales,
                          guardar, juntar_meses, mensuales_de_precios, nota, sospechoso)
from limpiadores.ocde import FUENTE as FUENTE_OCDE
from limpiadores.yahoo import FUENTE_EMPRESAS, moneda_de

FUENTE = "Tabla unificada"
FUENTE_MES = "Tabla mensual"
FUENTE_COMPARACION = "Comparación con Damodaran"
# clave -> (nombre para mostrar, país, categoría, moneda original, índice)
# Bienes raíces salió el 25/11/2026 (análisis mensual): no hay una serie mensual confiable.
CATALOGO = {
    "cetes_28": ("CETES a 28 días", "México", "segura", "MXN", ""),
    "cetes_91": ("CETES a 91 días", "México", "segura", "MXN", ""),
    "cetes_182": ("CETES a 182 días", "México", "segura", "MXN", ""),
    "cetes_364": ("CETES a 364 días", "México", "segura", "MXN", ""),
    "tbill_3m_usa": ("Bonos del gobierno de EE.UU. a 3 meses", "Estados Unidos", "segura", "USD", ""),
    "bono_tesoro_10a_usa": ("Bonos del gobierno de EE.UU. a 10 años", "Estados Unidos", "segura", "USD", ""),
    "sp500": ("Bolsa de EE.UU. (S&P 500, con dividendos)", "Estados Unidos", "indice", "USD", "S&P 500"),
    "bolsa_mexico": ("Bolsa Mexicana (índice OCDE, sin dividendos)", "México", "indice", "MXN", ""),
    "bolsa_usa": ("Bolsa de EE.UU. (índice OCDE, sin dividendos)", "Estados Unidos", "indice", "USD", ""),
    "bolsa_reino_unido": ("Bolsa del Reino Unido (índice OCDE, sin dividendos)", "Reino Unido", "indice", "GBP", ""),
    "bolsa_alemania": ("Bolsa de Alemania (índice OCDE, sin dividendos)", "Alemania", "indice", "EUR", ""),
    "bolsa_zona_euro": ("Bolsa de la zona euro (índice OCDE, sin dividendos)", "Zona euro", "indice", "EUR", ""),
    "bolsa_japon": ("Bolsa de Japón (índice OCDE, sin dividendos)", "Japón", "indice", "JPY", ""),
    "bonos_empresas_usa": ("Bonos de empresas de EE.UU.", "Estados Unidos", "otro", "USD", ""),
    "oro": ("Oro", "Mundial", "otro", "USD", ""),
    "bitcoin": ("Bitcoin", "Mundial", "cripto", "USD", ""),
}
REFERENCIA = "cetes_28"  # inversión casi sin riesgo contra la que se compara todo
MINIMO_ANIOS_EMPRESA = 3
COLUMNAS = ["anio", "clave", "inversion", "categoria", "tipo", "pais", "sector",
            "indice", "moneda", "rendimiento_original_pct", "variacion_dolar_pct",
            "variacion_moneda_pct", "rendimiento_pesos_pct", "inflacion_pct",
            "rendimiento_real_pct", "cetes_28_pct", "diferencia_vs_cetes_pct"]
COLUMNAS_CLAVE = ["anio", "clave", "inversion", "categoria", "moneda",
                  "rendimiento_original_pct", "variacion_moneda_pct",
                  "rendimiento_pesos_pct", "inflacion_pct", "rendimiento_real_pct",
                  "cetes_28_pct", "diferencia_vs_cetes_pct"]
# Tabla mensual: sin las columnas descriptivas (26/11/2026).
COLUMNAS_MES = ["anio", "mes", "clave", "moneda", "rendimiento_original_pct",
                "variacion_moneda_pct", "rendimiento_pesos_pct", "inflacion_pct",
                "rendimiento_real_pct"]
TOLERANCIA = 0.01         # puntos: 12 meses juntos contra el año (por redondeo)
# Puntos para CETES, porque su año es el promedio de sus subastas y no el de sus meses.
# CETES 364 se subastaba cada 4 semanas hasta julio de 2020 (desde entonces, cada
# semana): ese año tuvo 7 subastas de enero a junio, a ~7 %, y 27 de julio a diciembre,
# a ~4 %, así que el promedio de las subastas pesa más la segunda mitad y juntar los
# meses pesa igual cada mes (0.42 puntos de diferencia, medido el 26/11/2026).
TOLERANCIA_CETES = {"cetes_28": 0.05, "cetes_91": 0.05, "cetes_182": 0.05, "cetes_364": 0.5}
LIMITE_DAMODARAN = 2      # puntos: diferencia promedio aceptable contra Damodaran
# Inversiones que antes salían de Damodaran y ahora se comparan contra él.
COMPARABLES = {"sp500": "S&P 500 con dividendos (Yahoo ^SP500TR)", "oro": "Oro (Yahoo GLD)",
               "tbill_3m_usa": "T-Bill a 3 meses (FRED TB3MS)",
               "bono_tesoro_10a_usa": "Bono del Tesoro a 10 años (FRED GS10)",
               "bonos_empresas_usa": "Bonos de empresas (FRED BAA)"}
# Valor conocido, revisado a mano el 22/11/2026: Apple 2024 en pesos y ya sin inflación.
CONOCIDO = ("AAPL", 2024, 60.58, 54.09)


@dataclass(frozen=True)
class FuentesLimpias:
    """Lo que entregan los limpiadores, cada tabla con su nombre (ver main.py).

    frozen=True: una vez armada no se puede cambiar ninguna de sus tablas por otra. Los
    rendimientos anuales y los precios mensuales de una misma fuente van en pareja
    (indices / indices_precios, por ejemplo).
    """
    cetes: pd.DataFrame             # anio, plazo_dias y rendimiento_pct (promedio de las subastas)
    cetes_mes: pd.DataFrame         # anio, mes, plazo_dias y rendimiento_pct
    indicadores: pd.DataFrame       # dólar e inflación de cada año
    indicadores_mes: pd.DataFrame   # dólar e inflación de cada mes
    damodaran: pd.DataFrame | None  # solo para comprobar; None si no hay datos de su página
    fred_mes: pd.DataFrame          # T-Bill, bono a 10 años y bonos de empresas, por mes
    indices: pd.DataFrame           # S&P 500 y oro: rendimiento de cada año
    indices_precios: pd.DataFrame   # S&P 500 y oro: precio de cada mes
    bolsa: pd.DataFrame             # las 6 bolsas de la OCDE: rendimiento de cada año
    bolsa_precios: pd.DataFrame     # las 6 bolsas de la OCDE: índice de cada mes
    bitcoin: pd.DataFrame           # bitcoin: rendimiento de cada año
    bitcoin_precios: pd.DataFrame   # bitcoin: precio de cada mes
    empresas: pd.DataFrame          # empresas: rendimiento de cada año, con su moneda
    empresas_precios: pd.DataFrame  # empresas: precio de cada mes, ya corregido
    divisas: pd.DataFrame           # euro, libra y yen contra el peso, por año
    divisas_mes: pd.DataFrame       # euro, libra y yen contra el peso, por mes
    catalogo: pd.DataFrame          # las 935 empresas de Wikipedia
    fallidos: list                  # tickers para los que Yahoo no regresó datos

    def con_precios(self):
        """Parejas (rendimientos anuales, precios mensuales) de las fuentes que tienen precios."""
        return [(self.indices, self.indices_precios), (self.bolsa, self.bolsa_precios),
                (self.bitcoin, self.bitcoin_precios), (self.empresas, self.empresas_precios)]


def mensuales_originales(cetes_mes, fred_mes, con_precios):
    """Rendimiento de cada mes en su moneda original: clave, anio, mes y rendimiento_pct.

    con_precios es una lista de (rendimientos anuales, precios mensuales): de cada
    inversión se calculan solo los meses de los años que ya pasaron la limpieza.
    """
    partes = [cetes_mes.assign(clave="cetes_" + cetes_mes["plazo_dias"].astype(str))
              [["clave", "anio", "mes", "rendimiento_pct"]], fred_mes]
    partes += [mensuales_de_precios(precios, anual) for anual, precios in con_precios]
    return pd.concat(partes, ignore_index=True)


def anuales_desde_meses(mensual, anuales_con_precios):
    """Rendimiento de cada año juntando sus 12 meses (todas menos CETES).

    Con precios, debe dar lo mismo que diciembre contra diciembre (anuales_con_precios):
    se compara y se anota la diferencia máxima.
    """
    anual = juntar_meses(mensual[~mensual["clave"].str.startswith("cetes_")])
    incompletos = anual[anual["meses"] != 12]
    excluir(FUENTE, "años sin sus 12 meses (clave y año)",
            [f"{c} {a}" for c, a in incompletos[["clave", "anio"]].to_numpy()])
    anual = anual[anual["meses"] == 12].drop(columns="meses")

    diciembre = pd.concat([a[["clave", "anio", "rendimiento_pct"]] for a in anuales_con_precios])
    comparadas = anual.merge(diciembre, on=["clave", "anio"], suffixes=("", "_dic"))
    diferencia = (comparadas["rendimiento_pct"] - comparadas["rendimiento_pct_dic"]).abs().max()
    texto = (f"El rendimiento de cada año se obtiene juntando sus 12 meses: (1 + enero) × … × "
             f"(1 + diciembre) − 1. Con precios da lo mismo que diciembre contra diciembre "
             f"anterior: en las {len(comparadas):,} filas comparadas, la diferencia más grande "
             f"es de {diferencia:.1e} puntos. CETES sigue con el promedio de sus subastas.")
    print(f"   {texto}")
    nota(FUENTE, texto)
    if len(comparadas) != len(diciembre) or diferencia > 1e-6:
        aviso("juntar los 12 meses NO dio lo mismo que diciembre contra diciembre.")
    return anual


def juntar(fijas, empresas, catalogo):
    """Junta los rendimientos anuales de todas las fuentes con sus datos descriptivos."""
    fijas = fijas[fijas["anio"].between(ANIO_INICIO, ANIO_FIN)]
    datos = pd.DataFrame.from_dict(CATALOGO, orient="index",
                                   columns=["inversion", "pais", "categoria", "moneda", "indice"])
    fijas = fijas.merge(datos, left_on="clave", right_index=True, how="inner")
    fijas["sector"] = ""

    descripcion = catalogo.rename(columns={"ticker": "clave", "nombre": "inversion",
                                           "indices": "indice"})
    empresas = empresas.merge(descripcion[["clave", "inversion", "pais", "sector", "indice"]],
                              on="clave", how="inner")
    empresas["categoria"] = "empresa"
    df = pd.concat([fijas, empresas], ignore_index=True)
    return df.rename(columns={"rendimiento_pct": "rendimiento_original_pct"})


def variacion_moneda(df, dolar, divisa):
    """Cuánto cambió la moneda de cada fila contra el peso (0 si ya está en pesos)."""
    return np.select([df["moneda"] == "MXN", df["moneda"] == "USD"],
                     [0.0, df[dolar]], default=df[divisa])


def a_pesos_y_real(df):
    """Copia de df con rendimiento_pesos_pct y rendimiento_real_pct (mismas fórmulas por mes y año).

    No cambia la tabla que recibe (28/11/2026): regresa una nueva. Ejemplo, Apple en 2024:
    1.30705 × 1.22857 − 1 = 60.58 % en pesos, y 1.6058 ÷ 1.0421 − 1 = 54.09 % sin inflación.
    """
    original = df["rendimiento_original_pct"] / 100
    moneda = df["variacion_moneda_pct"] / 100
    pesos = ((1 + original) * (1 + moneda) - 1) * 100
    real = ((1 + pesos / 100) / (1 + df["inflacion_pct"] / 100) - 1) * 100
    return df.assign(rendimiento_pesos_pct=pesos, rendimiento_real_pct=real)


def redondear(df, columnas, decimales=4):
    """Copia de df con esas columnas redondeadas, para guardar el CSV."""
    return df.assign(**{columna: df[columna].round(decimales) for columna in columnas})


def convertir(df, indicadores, divisas):
    """Pasa a pesos, descuenta la inflación y compara contra CETES a 28 días."""
    df = df.merge(indicadores[["anio", "variacion_dolar_pct", "inflacion_pct"]],
                  on="anio", how="left")
    df = df.merge(divisas, on=["moneda", "anio"], how="left")
    df["variacion_moneda_pct"] = variacion_moneda(df, "variacion_dolar_pct", "variacion_pct")

    sin_cambio = df["variacion_moneda_pct"].isna()
    excluir(FUENTE_EMPRESAS, "años sin tipo de cambio de su moneda contra el peso "
                             "(ticker y año)",
            df.loc[sin_cambio, "clave"] + " " + df.loc[sin_cambio, "anio"].astype(str))
    df = a_pesos_y_real(df[~sin_cambio])
    cetes = (df[df["clave"] == REFERENCIA].set_index("anio")["rendimiento_pesos_pct"]
             .rename("cetes_28_pct"))
    df = df.merge(cetes, left_on="anio", right_index=True, how="left")
    df["diferencia_vs_cetes_pct"] = df["rendimiento_pesos_pct"] - df["cetes_28_pct"]
    df["tipo"] = np.where(df["categoria"] == "segura", "segura", "general")
    return df


def quitar_empresas_cortas(df, catalogo, fallidos):
    """Excluye empresas con menos de 3 años completos y las anota en el reporte."""
    anios = df[df["categoria"] == "empresa"].groupby("clave").size()
    con_datos = set(catalogo["ticker"]) - set(fallidos)
    conteo = {t: int(anios.get(t, 0)) for t in con_datos}
    cortas = sorted((t for t, n in conteo.items() if n < MINIMO_ANIOS_EMPRESA),
                    key=lambda t: (conteo[t], t))
    excluir(FUENTE_EMPRESAS, f"empresas con menos de {MINIMO_ANIOS_EMPRESA} años completos "
                             "(ticker y años)", [f"{t} ({conteo[t]})" for t in cortas])
    return df[~df["clave"].isin(cortas)]


def validar(df):
    """Revisa duplicados, nulos, años completos y un valor conocido. Devuelve el resultado."""
    resultados = []
    duplicados = int(df.duplicated(["anio", "clave"]).sum())
    resultados.append(f"Filas repetidas por año y clave: {duplicados}.")
    nulos = int(df[COLUMNAS_CLAVE].isna().sum().sum())
    resultados.append(f"Valores vacíos en las columnas clave: {nulos}.")
    anios = ANIO_FIN - ANIO_INICIO + 1
    fijas = df[df["categoria"].isin(["segura", "indice", "otro"])].groupby("clave").size()
    incompletas = fijas[fijas != anios].to_dict()
    esperado = {"oro": ANIO_FIN - 2005 + 1}  # GLD existe desde noviembre de 2004
    texto = (f"Inversiones fijas con los {anios} años completos: "
             f"{len(fijas) - len(incompletas)} de {len(fijas)}")
    if incompletas == esperado:
        texto += (f". El oro tiene {esperado['oro']}, como se esperaba: empieza en 2005 "
                  "porque el fondo GLD existe desde noviembre de 2004.")
    elif incompletas:
        texto += f" (incompletas: {incompletas}; se esperaba solo {esperado})."
    else:
        texto += "."
    resultados.append(texto)
    clave, anio, pesos, real = CONOCIDO
    fila = df[(df["clave"] == clave) & (df["anio"] == anio)]
    if len(fila):
        obtenido = fila.iloc[0][["rendimiento_pesos_pct", "rendimiento_real_pct"]].astype(float)
        bien = abs(obtenido.iloc[0] - pesos) < TOLERANCIA and abs(obtenido.iloc[1] - real) < TOLERANCIA
        resultados.append(f"Comprobación con un valor conocido: Apple en {anio} = "
                          f"{obtenido.iloc[0]:.2f} % en pesos y {obtenido.iloc[1]:.2f} % ya sin "
                          f"inflación (revisado a mano: {pesos} % y {real} %): "
                          f"{'coincide' if bien else 'NO coincide'}.")
    for texto in resultados:
        print(f"   {texto}")
        nota(FUENTE, texto)
    return resultados


def tabla_mensual(mensual, tabla, indicadores_mes, divisas_mes):
    """Pasa a pesos y sin inflación cada mes, solo de los años que quedaron en la tabla anual."""
    anios = tabla[["clave", "anio", "moneda"]]
    df = mensual.merge(anios, on=["clave", "anio"], how="inner")
    df = df.merge(indicadores_mes[["mes", "variacion_dolar_pct", "inflacion_pct"]],
                  on="mes", how="left")
    df = df.merge(divisas_mes.rename(columns={"variacion_pct": "variacion_divisa_pct"}),
                  on=["moneda", "mes"], how="left")
    df["variacion_moneda_pct"] = variacion_moneda(df, "variacion_dolar_pct",
                                                  "variacion_divisa_pct")
    df = df.rename(columns={"rendimiento_pct": "rendimiento_original_pct"})
    df = a_pesos_y_real(df)
    return df[COLUMNAS_MES].sort_values(["clave", "mes"]).reset_index(drop=True)


def validar_mensual(mes, tabla):
    """Revisa la tabla mensual: 12 meses por año, sin vacíos y que juntos den el año."""
    resultados = []
    esperadas = 12 * len(tabla)
    resultados.append(f"Filas: {len(mes):,} (12 meses × {len(tabla):,} años de la tabla anual "
                      f"= {esperadas:,}).")
    duplicados = int(mes.duplicated(["clave", "mes"]).sum())
    nulos = int(mes.isna().sum().sum())
    resultados.append(f"Filas repetidas por clave y mes: {duplicados}. Valores vacíos: {nulos}.")

    juntos = juntar_meses(mes, "rendimiento_real_pct").merge(
        tabla[["clave", "anio", "rendimiento_real_pct"]], on=["clave", "anio"],
        suffixes=("_meses", "_anio"))
    juntos["diferencia"] = (juntos["rendimiento_real_pct_meses"]
                            - juntos["rendimiento_real_pct_anio"]).abs()
    es_cetes = juntos["clave"].isin(TOLERANCIA_CETES)
    otras, cetes = juntos[~es_cetes], juntos[es_cetes]
    resultados.append(
        f"Los 12 meses juntos, ya sin inflación, contra el año: diferencia más grande de "
        f"{otras['diferencia'].max():.1e} puntos en {len(otras):,} años de las demás inversiones "
        f"(límite {TOLERANCIA}).")
    cetes_bien = True
    for clave, limite in TOLERANCIA_CETES.items():
        grupo = cetes[cetes["clave"] == clave]
        if grupo.empty:
            continue
        peor = grupo.loc[grupo["diferencia"].idxmax()]
        cetes_bien = cetes_bien and peor["diferencia"] <= limite
        resultados.append(f"{CATALOGO[clave][0]}: diferencia más grande de "
                          f"{peor['diferencia']:.3f} puntos ({int(peor['anio'])}; límite {limite}).")
    resultados.append("En CETES no da exacto porque su año es el promedio de las tasas de sus "
                      "subastas y no el de sus meses; su rendimiento anual no cambia. CETES 364 "
                      "se aleja más porque se subastaba cada 4 semanas hasta julio de 2020 (desde "
                      "entonces, cada semana): en 2020 hubo 7 subastas de enero a junio, a ~7 %, y "
                      "27 de julio a diciembre, a ~4 %, así que el promedio de las subastas pesa "
                      "más la segunda mitad, y juntar los meses pesa igual cada mes.")
    bien = (len(mes) == esperadas and duplicados == 0 and nulos == 0
            and (juntos["meses"] == 12).all()
            and otras["diferencia"].max() <= TOLERANCIA and cetes_bien)
    resultados.append("Resultado: " + ("todo cuadra." if bien else "HAY DIFERENCIAS, revisar."))
    for texto in resultados:
        print(f"   {texto}")
        nota(FUENTE_MES, texto)
    if not bien:
        aviso("la tabla mensual no cuadra con la anual (ver el reporte).")

    extremos = mes.loc[mes["rendimiento_original_pct"].abs() >= 100]
    if len(extremos):
        ejemplos = extremos.reindex(extremos["rendimiento_original_pct"].abs()
                                    .sort_values(ascending=False).index).head(5)
        nota(FUENTE_MES, f"Meses que subieron o bajaron 100 % o más en su moneda: {len(extremos)} "
                         "(no se borraron; los precios ya pasaron la corrección de escala). "
                         "Los más grandes: " + ", ".join(
                             f"{f.clave} {f.mes} ({f.rendimiento_original_pct:+.1f} %)"
                             for f in ejemplos.itertuples()) + ".")
    nota(FUENTE_MES, "Por mes se usan las mismas fórmulas que por año: el dólar y el euro, la "
                     "libra y el yen al cierre de cada mes, y la inflación del mes (INPC del mes "
                     "contra el del mes anterior). Ejemplo, Apple en enero de 2024: −4.22 % en "
                     "dólares; el dólar subió 1.44 % (16.92 -> 17.16 pesos), así que en pesos fue "
                     "−2.84 %, y ya sin la inflación del mes (0.89 %), −3.70 %.")
    nota(FUENTE_MES, "La tabla mensual no trae el nombre, el país, el sector ni el índice: "
                     "están en rendimientos_anuales.csv, con la misma clave (así pesa ~3 veces "
                     "menos). Por las condiciones de Yahoo no se sube a MongoDB Atlas.")
    return bien


def nota_promedios_ocde(mes):
    """Anota (con números en vivo) que los valores mensuales de la OCDE son promedios del mes.

    Un promedio de todos los días del mes se mueve más suave que el precio del último
    día: se nota en que el cambio de un mes se parece al del siguiente (autocorrelación)
    y en una volatilidad más baja. Decisión del 26/11/2026: se dejan
    y se avisa.
    """
    original = mes.pivot(index="mes", columns="clave", values="rendimiento_original_pct")
    bolsas = [c for c in CATALOGO if c.startswith("bolsa_") and c in original]
    parecido = {c: original[c].dropna().autocorr(1) for c in bolsas}
    if "sp500" in original and "bolsa_usa" in original:
        comunes = original[["sp500", "bolsa_usa"]].dropna()
        vol = comunes.std() * np.sqrt(12)
        comparacion = (f" En EE. UU., la volatilidad al año de la bolsa de la OCDE es de "
                       f"{vol['bolsa_usa']:.1f} %, y la del S&P 500 con precio de cierre, de "
                       f"{vol['sp500']:.1f} %; en el S&P 500 el parecido es de "
                       f"{original['sp500'].dropna().autocorr(1):.2f}.")
    else:
        comparacion = ""
    nota(FUENTE_OCDE, "Los valores mensuales de la OCDE son el PROMEDIO de los días de cada mes, "
                      "no el precio del último día. Un promedio se mueve más suave: el cambio de "
                      "un mes se parece al del siguiente (de "
                      f"{min(parecido.values()):.2f} a {max(parecido.values()):.2f} en las 6 bolsas, "
                      "cuando con precios de cierre es casi 0)." + comparacion +
                      " Por eso, medido por mes, su riesgo sale un poco más bajo de lo que es. "
                      "Se dejan así (decisión del 26/11/2026) y se avisa; su ganancia al año no "
                      "cambia.")


def comparar_damodaran(anual_usd, damodaran):
    """Compara, año por año, los 12 meses juntos contra el dato anual de Damodaran.

    anual_usd: clave, anio y rendimiento_pct (en dólares) de las inversiones de
    COMPARABLES. Guarda generales/comparacion_damodaran.csv y anota en el reporte la
    diferencia promedio y la más grande de cada inversión. Si el promedio pasa de
    LIMITE_DAMODARAN puntos, solo avisa.
    """
    if damodaran is None:
        texto = "No se comparó contra Damodaran porque no hay datos de su página."
        aviso(texto)
        nota(FUENTE_COMPARACION, texto)
        return None
    nuestra = anual_usd[anual_usd["clave"].isin(COMPARABLES)
                        & anual_usd["anio"].between(ANIO_INICIO, ANIO_FIN)]
    suya = damodaran.rename(columns={"inversion": "clave", "rendimiento_usd_pct": "damodaran_pct"})
    df = nuestra.merge(suya[["clave", "anio", "damodaran_pct"]], on=["clave", "anio"], how="left")
    df = df.rename(columns={"rendimiento_pct": "juntando_meses_pct"})
    sin_dato = df[df["damodaran_pct"].isna()]
    if len(sin_dato):
        anios = sorted(set(sin_dato["anio"]))
        nota(FUENTE_COMPARACION, f"Damodaran todavía no publica {', '.join(map(str, anios))}: "
                                 "esos años no se compararon (no detiene el análisis).")
    df = df.dropna(subset=["damodaran_pct"]).copy()
    df["diferencia_puntos"] = df["juntando_meses_pct"] - df["damodaran_pct"]
    df["inversion"] = df["clave"].map(COMPARABLES)

    nota(FUENTE_COMPARACION, "Damodaran ya no es una inversión: sirve para comprobar que las "
                             "fuentes mensuales están bien. Cada año se juntan los 12 meses (en "
                             "dólares) y se comparan contra su dato anual. Se revisa el promedio "
                             f"de todos los años, que debe quedar a menos de {LIMITE_DAMODARAN} "
                             "puntos; un año suelto puede alejarse más (por ejemplo, porque "
                             "Damodaran toma el precio de cierre de otra fuente).")
    for clave, nombre in COMPARABLES.items():
        grupo = df[df["clave"] == clave]
        if grupo.empty:
            continue
        promedio = grupo["diferencia_puntos"].abs().mean()
        peor = grupo.loc[grupo["diferencia_puntos"].abs().idxmax()]
        correlacion = grupo["juntando_meses_pct"].corr(grupo["damodaran_pct"])
        bien = promedio < LIMITE_DAMODARAN
        texto = (f"{nombre}: {len(grupo)} años ({grupo['anio'].min()}-{grupo['anio'].max()}); "
                 f"diferencia promedio {promedio:.2f} puntos, la más grande "
                 f"{abs(peor['diferencia_puntos']):.2f} en {int(peor['anio'])} "
                 f"({peor['juntando_meses_pct']:.2f} % contra {peor['damodaran_pct']:.2f} %); "
                 f"se mueven igual en {correlacion:.3f} (1 = idénticas). "
                 + ("Dentro del límite." if bien else "FUERA del límite: revisar."))
        print(f"   {texto}")
        nota(FUENTE_COMPARACION, texto)
        if not bien:
            aviso(f"{nombre} se aleja de Damodaran {promedio:.2f} puntos en promedio.")
            sospechoso(FUENTE_COMPARACION, texto)
    columnas = ["anio", "clave", "inversion", "juntando_meses_pct", "damodaran_pct",
                "diferencia_puntos"]
    df = df[columnas].sort_values(["clave", "anio"]).reset_index(drop=True)
    df[columnas[3:]] = df[columnas[3:]].round(4)
    guardar(df, "comparacion_damodaran", FUENTE_COMPARACION)
    filas_finales(FUENTE_COMPARACION, len(df))
    return df


def tabla_anual(fuentes, anual):
    """La tabla anual en pesos y sin inflación: CETES, las demás inversiones fijas y las empresas.

    anual: el rendimiento de cada año juntando sus 12 meses (anuales_desde_meses). CETES
    conserva el promedio de sus subastas. Las empresas conservan su moneda; las demás la
    toman del CATALOGO. Se regresa sin redondear (las comprobaciones usan todos los decimales).
    """
    cetes = fuentes.cetes
    empresas_anual = fuentes.empresas[["clave", "anio", "moneda"]].merge(anual, on=["clave", "anio"])
    fijas = pd.concat([
        cetes.assign(clave="cetes_" + cetes["plazo_dias"].astype(str))[["anio", "clave", "rendimiento_pct"]],
        anual[~anual["clave"].isin(set(empresas_anual["clave"]))],
    ], ignore_index=True)
    df = juntar(fijas, empresas_anual, fuentes.catalogo)
    df = convertir(df, fuentes.indicadores, fuentes.divisas)
    df = quitar_empresas_cortas(df, fuentes.catalogo, fuentes.fallidos)
    return df[COLUMNAS].sort_values(["categoria", "clave", "anio"]).reset_index(drop=True)


def guardar_empresas(tabla, catalogo, fallidos):
    """Guarda apoyo/empresas.csv: el catálogo con su moneda, sus años y si entró al análisis.

    tabla: la tabla anual ya terminada (de ella salen los años de cada empresa).
    """
    anios = tabla[tabla["categoria"] == "empresa"].groupby("clave")["anio"]
    empresas = catalogo.copy()
    empresas["moneda"] = empresas["ticker"].map(moneda_de)
    empresas["anios_disponibles"] = empresas["ticker"].map(anios.size()).fillna(0).astype(int)
    empresas["primer_anio"] = empresas["ticker"].map(anios.min()).astype("Int64")
    empresas["ultimo_anio"] = empresas["ticker"].map(anios.max()).astype("Int64")
    empresas["en_analisis"] = empresas["anios_disponibles"] >= MINIMO_ANIOS_EMPRESA
    empresas["motivo_exclusion"] = np.select(
        [empresas["ticker"].isin(fallidos), ~empresas["en_analisis"]],
        ["Yahoo no regresó datos", f"menos de {MINIMO_ANIOS_EMPRESA} años completos"], "")
    guardar(empresas[["nombre", "ticker", "pais", "sector", "sector_original", "indices",
                      "moneda", "anios_disponibles", "primer_anio", "ultimo_anio",
                      "en_analisis", "motivo_exclusion"]], "empresas", FUENTE)


def unificar(fuentes):
    """Genera rendimientos_mensuales.csv, rendimientos_anuales.csv y empresas.csv.

    fuentes: lo que entregaron los limpiadores (FuentesLimpias). Devuelve (tabla anual,
    tabla mensual), redondeadas a 4 decimales, como se guardan.
    """
    con_precios = fuentes.con_precios()
    mensual = mensuales_originales(fuentes.cetes_mes, fuentes.fred_mes, con_precios)
    anual = anuales_desde_meses(mensual, [rendimientos for rendimientos, _ in con_precios])
    df = tabla_anual(fuentes, anual)

    # Las comprobaciones de la tabla mensual usan los valores sin redondear.
    mes = tabla_mensual(mensual, df, fuentes.indicadores_mes, fuentes.divisas_mes)
    validar_mensual(mes, df)
    nota_promedios_ocde(mes)
    comparar_damodaran(anual, fuentes.damodaran)

    df = redondear(df, COLUMNAS[9:])
    validar(df)
    guardar(df, "rendimientos_anuales", FUENTE)
    filas_finales(FUENTE, len(df))
    mes = redondear(mes, COLUMNAS_MES[4:])
    guardar(mes, "rendimientos_mensuales", FUENTE_MES)
    filas_finales(FUENTE_MES, len(mes))
    guardar_empresas(df, fuentes.catalogo, fuentes.fallidos)
    return df, mes


def unir_precios(fuentes, claves_finales):
    """Guarda los precios mensuales limpios de las inversiones que quedaron en el análisis.

    fuentes: FuentesLimpias (se usan sus precios mensuales); claves_finales: las claves que
    quedaron en la tabla anual.
    """
    bolsa_m = fuentes.bolsa_precios.assign(
        moneda=fuentes.bolsa_precios["clave"].map({c: d[3] for c, d in CATALOGO.items()}),
        volumen=np.nan, categoria="indice")
    indices_m = fuentes.indices_precios.assign(
        categoria=fuentes.indices_precios["clave"].map({c: d[2] for c, d in CATALOGO.items()}))
    partes = [fuentes.empresas_precios.assign(categoria="empresa"),
              fuentes.bitcoin_precios.assign(categoria="cripto"), bolsa_m, indices_m]
    df = pd.concat(partes, ignore_index=True)
    df = df[df["clave"].isin(claves_finales)]

    fuera = df["anio"] > ANIO_FIN
    excluir(FUENTE, f"precios mensuales posteriores a {ANIO_FIN} (año incompleto, "
                    "clave y mes)",
            df.loc[fuera, "clave"] + " " + df.loc[fuera, "fecha"].dt.strftime("%Y-%m"))
    df = df[~fuera & (df["anio"] >= ANIO_INICIO - 1)].copy()
    nota(FUENTE, "precios_mensuales_limpios.csv solo incluye inversiones que quedaron en el "
                 "análisis. La columna anio_completo marca los años sin sus 12 meses. "
                 "Esos meses se conservan pero no se rellenan. Con estos precios se calculan "
                 "los rendimientos de cada mes (rendimientos_mensuales.csv).")
    df["fecha"] = df["fecha"].dt.strftime("%Y-%m-%d")
    df = df[["clave", "categoria", "moneda", "fecha", "anio", "precio", "volumen",
             "anio_completo"]].sort_values(["categoria", "clave", "fecha"])
    guardar(df, "precios_mensuales_limpios", FUENTE)
    return df
