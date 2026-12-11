"""Limpieza de las tablas de Damodaran (bonos de EE.UU. e inversiones con riesgo).

Desde el 26/11/2026 (análisis mensual) Damodaran solo sirve
para COMPROBAR: el S&P 500 y el oro salen de Yahoo y los bonos de FRED, mes a mes.
Juntando los 12 meses de cada año se comparan contra Damodaran (ver unificar.py).
Por eso, si falta su archivo o cambió su formato, la limpieza sigue sin la
comparación y lo avisa (antes se detenía).
"""
import pandas as pd

from herramientas import (DatosFaltantes, a_numero, aviso, excluir, filas_finales,
                          guardar, leer_crudo, marcar_nulos, nota,
                          quitar_duplicados, quitar_nulos, ruta_crudo)

FUENTE = "Damodaran"
# Palabra que aparece en el título original -> nombre corto de la inversión.
# Reconocer por palabra arregla títulos con notas pegadas, como "Gold*".
NOMBRES = {
    "T.Bill": "tbill_3m_usa",
    "T. Bond": "bono_tesoro_10a_usa",
    "S&P 500": "sp500",
    "Small cap": "acciones_pequenas_usa",
    "Baa": "bonos_empresas_usa",
    "Real Estate": "bienes_raices_usa",
    "Gold": "oro",
}
# Ya no se usan: las acciones pequeñas, porque ahora hay empresas individuales de
# Yahoo Finance; los bienes raíces, porque salieron del análisis (25/11/2026): la serie
# mensual que existe (Case-Shiller) está suavizada y haría ver más segura esa inversión.
QUITAR = {"acciones_pequenas_usa": "acciones pequeñas de EE.UU. (US Small cap): ya no se "
                                   "usan porque ahora hay empresas individuales (filas de año)",
          "bienes_raices_usa": "bienes raíces de EE.UU.: salieron del análisis porque no hay "
                               "una serie mensual confiable (la de Case-Shiller está "
                               "suavizada) (filas de año)"}


def limpiar_tabla(nombre_csv):
    """Convierte una tabla cruda de Damodaran en filas año, inversión y rendimiento.

    La tabla cruda trae dos filas de títulos: la primera dice si la columna es
    rendimiento anual ("Annual Returns") o valor acumulado de $100, y la
    segunda dice la inversión. Solo se conservan los rendimientos anuales y
    las filas cuyo primer valor es un año (se descartan títulos, filas
    vacías y notas).
    """
    df = leer_crudo(nombre_csv, FUENTE)
    # Fallo temprano (28/11/2026): sin sus dos renglones de títulos y al menos un año, la
    # tabla no se puede leer. Antes un archivo vacío daba IndexError y detenía la limpieza.
    if len(df) < 3 or len(df.columns) < 2:
        raise DatosFaltantes(f"{nombre_csv}.csv no tiene el formato esperado (dos renglones "
                             "de títulos y una columna de años).")
    grupos, titulos = df.iloc[0], df.iloc[1]
    es_anio = df.iloc[:, 0].str.fullmatch(r"\d{4}")
    print(f"   Se quitaron {(~es_anio).sum()} filas de títulos, vacías o de notas.")
    datos = df[es_anio]

    columnas = {}
    for col in df.columns[1:]:
        if "Annual Returns" not in grupos[col]:
            continue  # valor acumulado de $100: no se usa
        nombre = next((n for clave, n in NOMBRES.items() if clave in titulos[col]), None)
        if nombre is None:
            raise DatosFaltantes(f"Columna desconocida en {nombre_csv}: {titulos[col]}")
        columnas[col] = nombre
    descartadas = len(df.columns) - 1 - len(columnas)
    print(f"   Se descartaron {descartadas} columnas de valor acumulado de $100.")

    largo = (datos[[df.columns[0], *columnas]]
             .rename(columns={df.columns[0]: "anio", **columnas})
             .melt(id_vars="anio", var_name="inversion", value_name="texto"))
    largo = marcar_nulos(largo, ["texto"])
    largo["anio"] = largo["anio"].astype(int)
    largo["rendimiento_usd_pct"] = a_numero(largo["texto"], f"rendimientos de {nombre_csv}", FUENTE)
    return largo.drop(columns="texto"), descartadas


def limpiar_damodaran():
    """Limpia las dos tablas de Damodaran y devuelve sus rendimientos anuales en dólares.

    Guarda todos los años (1928 a 2025) en dos archivos, igual que en data/crudo/:
      - data/limpio/seguras/rendimientos_usa_seguras.csv: T-Bill y bono del Tesoro.
      - data/limpio/generales/rendimientos_usa_generales.csv: S&P 500, bonos de
        empresas y oro.
    Solo se usan para comparar (unificar.py). Devuelve None si falta algún archivo
    o si su formato cambió: la limpieza sigue sin la comparación.
    """
    faltan = [n for n in ("damodaran_bonos_usa", "damodaran_riesgo") if not ruta_crudo(n).exists()]
    if faltan:
        texto = (f"falta {', '.join(f'{n}.csv' for n in faltan)} (la página de Damodaran no "
                 "respondió y no había datos guardados). Se sigue sin la comparación con "
                 "Damodaran: solo sirve para comprobar.")
        aviso(texto)
        nota(FUENTE, texto[0].upper() + texto[1:])
        return None
    try:
        bonos, desc_bonos = limpiar_tabla("damodaran_bonos_usa")
        riesgo, desc_riesgo = limpiar_tabla("damodaran_riesgo")
    except DatosFaltantes as error:
        aviso(f"{error} Se sigue sin la comparación con Damodaran.")
        nota(FUENTE, f"{error} Se siguió sin la comparación con Damodaran.")
        return None
    largo = pd.concat([bonos, riesgo], ignore_index=True)
    nota(FUENTE, f"Se descartaron {desc_bonos + desc_riesgo} columnas de valor "
                 "acumulado de $100. Solo se conservan los rendimientos anuales.")
    nota(FUENTE, "Los títulos se reconocen por palabra clave, lo que arregla notas "
                 "pegadas como \"Gold*\" o \"S&P 500 (includes dividends)3\".")

    for inversion, motivo in QUITAR.items():
        quitar = largo["inversion"] == inversion
        excluir(FUENTE, motivo, largo.loc[quitar, "anio"].astype(str))
        largo = largo[~quitar]
    nota(FUENTE, "Desde el análisis mensual (26/11/2026), Damodaran solo sirve para comprobar: "
                 "el S&P 500 y el oro salen de Yahoo y los bonos de FRED, mes a mes. Ver "
                 "\"Comparación con Damodaran\".")

    largo = quitar_duplicados(largo, ["anio", "inversion"], FUENTE, "Damodaran")
    largo = quitar_nulos(largo, ["rendimiento_usd_pct"], FUENTE, "Damodaran")
    largo = largo.sort_values(["inversion", "anio"]).reset_index(drop=True)
    print(f"   {largo['inversion'].nunique()} inversiones, de "
          f"{largo['anio'].min()} a {largo['anio'].max()}.")
    seguras = largo["inversion"].isin(set(bonos["inversion"]))  # vienen de damodaran_bonos_usa
    guardar(largo[seguras], "rendimientos_usa_seguras", FUENTE)
    guardar(largo[~seguras], "rendimientos_usa_generales", FUENTE)
    filas_finales(FUENTE, len(largo))
    return largo
