"""
Herramientas comunes de la limpieza.

Rutas, periodo de análisis, lectura de los CSV crudos, conversión de texto a
número, nulos, duplicados, rendimientos anuales y mensuales a partir de
precios mensuales, juntar meses en años y guardado de los CSV limpios.

Cada corrección se imprime en consola y se anota en el diccionario
`reporte`, con el que reporte.py escribe data/limpio/reporte_limpieza.md.
"""
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")  # evita caracteres raros en la consola

# ----------------------------------------------------------------------
# Configuración general
# ----------------------------------------------------------------------
# Mismas reglas que en extraccion/apoyo.py: las rutas parten de la ubicación
# del programa, no de la carpeta desde donde se ejecuta el comando.
if getattr(sys, "frozen", False):
    CARPETA_PROYECTO = Path(sys.executable).resolve().parent
else:
    CARPETA_PROYECTO = Path(__file__).resolve().parents[2]  # Transformacion/<etapa>/ -> proyecto
CARPETA_CRUDO = CARPETA_PROYECTO / "data" / "crudo"
CARPETA_LIMPIO = CARPETA_PROYECTO / "data" / "limpio"
CARPETA_LIMPIO.mkdir(parents=True, exist_ok=True)
# Subcarpeta de cada archivo limpio, con los mismos grupos que data/crudo/.
# La tabla final une los tres grupos, por eso va en la raíz de data/limpio/.
# Desde el 26/11/2026 (fase M2 del análisis mensual) también van las tablas mensuales.
GRUPOS_LIMPIO = {
    "": ["rendimientos_anuales", "rendimientos_mensuales"],
    "apoyo": ["tipo_cambio_diario", "inpc_mensual", "indicadores_anuales",
              "indicadores_mensuales", "divisas_anuales", "divisas_mensuales", "empresas"],
    "seguras": ["cetes_semanal", "rendimientos_usa_seguras", "bonos_usa_mensuales"],
    "generales": ["rendimientos_usa_generales", "bonos_empresas_mensuales",
                  "comparacion_damodaran", "bolsa_mensual",
                  "precios_mensuales_limpios", "correcciones_precios"],
}
CARPETA_DE = {nombre: grupo for grupo, nombres in GRUPOS_LIMPIO.items() for nombre in nombres}

# Periodo de análisis: años completos desde 2001. El año 2000 solo sirve de
# punto de partida. ANIO_FIN ya no es fijo (25/11/2026): es el año
# pasado, si todas las fuentes ya tienen su diciembre; se calcula con
# calcular_anio_fin(), más abajo. El 25/11/2026 da 2025.
ANIO_INICIO = 2001

# Textos que significan "sin dato" en los archivos crudos.
VALORES_NULOS = {"", "N/E", "-", "nan", "NaN", "None", "null"}

# Archivos limpios guardados, para el resumen final: (nombre, filas)
guardados = []
# Lo que pasó en cada fuente, para el reporte de limpieza.
reporte = {}


class DatosFaltantes(Exception):
    """Falta un archivo crudo o no tiene el formato esperado."""


# ----------------------------------------------------------------------
# Registro para el reporte
# ----------------------------------------------------------------------
def seccion(fuente):
    """Devuelve (y crea si hace falta) el apartado del reporte de una fuente."""
    return reporte.setdefault(fuente, {
        "antes": 0, "despues": 0, "nulos": 0, "dup_exactos": 0, "dup_llave": 0,
        "excluidos": [], "sospechosos": [], "notas": [], "salidas": [],
        "correcciones": [],
    })


def corregido(fuente, filas):
    """Anota correcciones de errores (lista de diccionarios, una fila por caso)."""
    seccion(fuente)["correcciones"] += list(filas)


def excluir(fuente, motivo, elementos):
    """Anota registros que se dejaron fuera y por qué (con algunos ejemplos)."""
    elementos = list(elementos)
    if not elementos:
        return
    seccion(fuente)["excluidos"].append((motivo, len(elementos), elementos[:12]))
    print(f"   Excluidos {len(elementos)}: {motivo}.")


def nota(fuente, texto):
    """Anota una aclaración o decisión para el reporte."""
    seccion(fuente)["notas"].append(texto)


def sospechoso(fuente, texto):
    """Anota un valor raro que no se borra, para que alguien lo revise."""
    seccion(fuente)["sospechosos"].append(texto)


def filas_finales(fuente, cantidad):
    """Anota cuántas filas quedaron en el resultado limpio de la fuente."""
    seccion(fuente)["despues"] = int(cantidad)


def aviso(texto):
    """Imprime una advertencia de validación."""
    print(f"   AVISO: {texto}")


# ----------------------------------------------------------------------
# Lectura y guardado
# ----------------------------------------------------------------------
def ruta_crudo(nombre):
    """Busca <nombre>.csv en las subcarpetas de data/crudo/ (apoyo, seguras, generales).

    Devuelve la ruta aunque no exista, para poder avisar cuál falta.
    """
    encontradas = sorted(CARPETA_CRUDO.glob(f"*/{nombre}.csv"))
    return encontradas[0] if encontradas else CARPETA_CRUDO / f"{nombre}.csv"


def _leer_para_periodo(nombre, columnas=None):
    """Lee solo las columnas que necesita calcular_anio_fin(). None si no se puede."""
    ruta = ruta_crudo(nombre)
    if not ruta.exists():
        return None
    try:
        return pd.read_csv(ruta, dtype=str, keep_default_na=False,
                           encoding="utf-8-sig", usecols=columnas)
    except (OSError, ValueError):
        return None


def fuentes_sin_diciembre(anio, crudos):
    """Nombres de las fuentes que todavía no tienen datos de diciembre de ese año.

    Ejemplo: el INPC de diciembre lo publica Banxico a mediados de enero y
    FRED publica el promedio de diciembre en los primeros días de enero. Un
    archivo que no existe no se revisa aquí: su limpiador avisa que falta.
    FRED y los índices de Yahoo (^SP500TR y GLD) se revisan desde el 26/11/2026
    (análisis mensual): cada una de sus series debe tener su diciembre.
    Damodaran ya NO se revisa (26/11/2026): desde el
    análisis mensual solo sirve para comprobar, y actualiza su tabla en enero
    o febrero. Si todavía no tiene el último año, ese año no se compara.
    """
    faltan = []
    banxico = crudos["banxico_apoyo"]
    if banxico is not None:
        for serie, texto in (("inpc", "inflación (Banxico)"), ("tipo_cambio_fix", "dólar (Banxico)")):
            if not banxico.loc[banxico["serie"] == serie, "fecha"].str.endswith(f"/12/{anio}").any():
                faltan.append(texto)
    cetes = crudos["banxico_cetes"]
    if cetes is not None and not cetes["fecha"].str.endswith(f"/12/{anio}").any():
        faltan.append("CETES (Banxico)")
    bce = crudos["bce_divisas"]
    if bce is not None and not bce["fecha"].str.startswith(f"{anio}-12").any():
        faltan.append("divisas (BCE)")
    ocde = crudos["oecd_acciones"]
    if ocde is not None:
        con_diciembre = ocde.loc[ocde["TIME_PERIOD"] == f"{anio}-12", "REF_AREA"].nunique()
        if con_diciembre < ocde["REF_AREA"].nunique():
            faltan.append("bolsas (OCDE)")
    tablas_fred = [crudos.get(nombre) for nombre in ("fred_tasas_seguras", "fred_bonos_empresas")]
    for tabla in tablas_fred:
        if tabla is None:
            continue
        con_dato = tabla[(tabla["fecha"] == f"{anio}-12-01")
                         & ~tabla["valor"].isin(VALORES_NULOS | {"."})]
        if set(con_dato["serie"]) != set(tabla["serie"]):
            faltan.append("tasas de EE. UU. (FRED)")
            break
    indices = crudos.get("yahoo_indices")
    if indices is not None:
        con_diciembre = indices.loc[indices["fecha"].str.startswith(f"{anio}-12"), "ticker"]
        if con_diciembre.nunique() < indices["ticker"].nunique():
            faltan.append("S&P 500 y oro (Yahoo)")
    return faltan


def calcular_anio_fin():
    """Último año completo del análisis y, si se tuvo que bajar, por qué.

    Empieza en el año pasado (el 25/11/2026: 2025). Si alguna fuente todavía no
    tiene su diciembre, baja un año, para que nunca entre un año a medias.
    Devuelve (anio, motivos).
    """
    crudos = {
        "banxico_apoyo": _leer_para_periodo("banxico_apoyo", ["serie", "fecha"]),
        "banxico_cetes": _leer_para_periodo("banxico_cetes", ["fecha"]),
        "bce_divisas": _leer_para_periodo("bce_divisas", ["fecha"]),
        "oecd_acciones": _leer_para_periodo("oecd_acciones", ["REF_AREA", "TIME_PERIOD"]),
        "fred_tasas_seguras": _leer_para_periodo("fred_tasas_seguras", ["serie", "fecha", "valor"]),
        "fred_bonos_empresas": _leer_para_periodo("fred_bonos_empresas",
                                                  ["serie", "fecha", "valor"]),
        "yahoo_indices": _leer_para_periodo("yahoo_indices", ["ticker", "fecha"]),
    }
    anio = date.today().year - 1
    motivos = []
    while anio > ANIO_INICIO:
        faltan = fuentes_sin_diciembre(anio, crudos)
        if not faltan:
            break
        motivos.append(f"{anio} todavía no se analiza: faltan los datos de diciembre de "
                       f"{', '.join(faltan)}.")
        anio -= 1
    return anio, motivos


ANIO_FIN, MOTIVOS_ANIO_FIN = calcular_anio_fin()


def ruta_limpio(nombre):
    """Ruta de data/limpio/<grupo>/<nombre>.csv según GRUPOS_LIMPIO."""
    if nombre not in CARPETA_DE:
        raise ValueError(f"'{nombre}' no está en GRUPOS_LIMPIO (Transformacion/limpieza/herramientas.py).")
    return CARPETA_LIMPIO / CARPETA_DE[nombre] / f"{nombre}.csv"


def leer_crudo(nombre, fuente, columnas=()):
    """Lee data/crudo/<grupo>/<nombre>.csv como texto, sin interpretar ningún valor.

    columnas: las que necesita el limpiador. Si falta alguna, se detiene aquí, antes de
    limpiar nada, y dice cuál falta (fallo temprano, 28/11/2026): si una página cambiara su
    formato, el error ya no saldría a la mitad como "KeyError: 'fecha'".
    """
    ruta = ruta_crudo(nombre)
    if not ruta.exists():
        raise DatosFaltantes(
            f"No existe {ruta.relative_to(CARPETA_PROYECTO)}. "
            "Ejecuta primero la extracción.")
    df = pd.read_csv(ruta, dtype=str, keep_default_na=False,
                     encoding="utf-8-sig")
    faltan = [columna for columna in columnas if columna not in df.columns]
    if faltan:
        raise DatosFaltantes(
            f"{ruta.relative_to(CARPETA_PROYECTO)} no tiene las columnas {', '.join(faltan)}: "
            "la página pudo cambiar su formato o el archivo está dañado.")
    seccion(fuente)["antes"] += len(df)
    print(f"   Leído: {ruta.relative_to(CARPETA_PROYECTO)} ({len(df)} filas)")
    return df


def guardar(df, nombre, fuente):
    """Guarda el DataFrame limpio en data/limpio/<grupo>/<nombre>.csv con acentos para Excel."""
    ruta = ruta_limpio(nombre)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(ruta, index=False, encoding="utf-8-sig")
    print(f"   Guardado: {ruta.relative_to(CARPETA_PROYECTO)} ({len(df)} filas)")
    guardados.append((nombre, len(df)))
    seccion(fuente)["salidas"].append((nombre, len(df)))


# ----------------------------------------------------------------------
# Correcciones
# ----------------------------------------------------------------------
def marcar_nulos(df, columnas):
    """Convierte "N/E", vacíos, "-" y similares en nulos reales. No borra filas."""
    df = df.copy()
    for columna in columnas:
        es_nulo = df[columna].astype(str).str.strip().isin(VALORES_NULOS)
        df[columna] = df[columna].where(~es_nulo)
    return df


def a_numero(serie, descripcion, fuente):
    """Convierte texto como "43.81%", "$ 1,157.95" o "4.28" en número.

    Los valores que no se pueden convertir quedan nulos y se avisa.
    """
    texto = serie.astype("string").str.replace(r"[%$,\s]", "", regex=True)
    numeros = pd.to_numeric(texto, errors="coerce").astype(float)
    malos = numeros.isna() & serie.notna()
    if malos.any():
        ejemplos = sorted(set(serie[malos]))[:5]
        aviso(f"{malos.sum()} valores de {descripcion} no son números: {ejemplos}")
        nota(fuente, f"{malos.sum()} valores de {descripcion} no eran números "
                     f"y quedaron vacíos (ejemplos: {ejemplos}).")
    return numeros


def quitar_duplicados(df, llave, fuente, descripcion):
    """Quita filas idénticas y luego filas repetidas por llave (se queda la última)."""
    exactos = df.duplicated()
    df = df[~exactos]
    por_llave = df.duplicated(subset=llave, keep="last")
    df = df[~por_llave]
    apartado = seccion(fuente)
    apartado["dup_exactos"] += int(exactos.sum())
    apartado["dup_llave"] += int(por_llave.sum())
    print(f"   Duplicados en {descripcion}: {exactos.sum()} exactos y "
          f"{por_llave.sum()} por llave ({', '.join(llave)}).")
    return df


def quitar_nulos(df, columnas, fuente, descripcion):
    """Quita las filas que tienen vacía alguna de las columnas indicadas."""
    vacias = df[columnas].isna().any(axis=1)
    seccion(fuente)["nulos"] += int(vacias.sum())
    print(f"   Filas sin valor en {descripcion}: {vacias.sum()} eliminadas.")
    return df[~vacias]


# ----------------------------------------------------------------------
# Rendimientos anuales a partir de precios mensuales
# ----------------------------------------------------------------------
def marcar_anios_completos(mensual):
    """Agrega anio y anio_completo (True si ese año tiene sus 12 meses).

    mensual debe tener las columnas clave, fecha y precio, sin duplicados.
    """
    mensual = mensual.copy()
    mensual["anio"] = mensual["fecha"].dt.year
    meses = mensual.groupby(["clave", "anio"])["fecha"].transform("nunique")
    mensual["anio_completo"] = meses == 12
    return mensual


def anuales_en_periodo(mensual, fuente):
    """Rendimiento de cada año: precio de diciembre contra diciembre anterior.

    Solo se calcula para años dentro del periodo, con sus 12 meses y con el
    precio de diciembre del año anterior. Los demás se excluyen y se anotan
    en el reporte, sin rellenar nada.
    """
    grupos = (mensual.groupby(["clave", "anio"])["anio_completo"].first()
              .reset_index())
    diciembre = (mensual[mensual["fecha"].dt.month == 12]
                 .set_index(["clave", "anio"])["precio"])
    llave_actual = pd.MultiIndex.from_arrays([grupos["clave"], grupos["anio"]])
    llave_previa = pd.MultiIndex.from_arrays([grupos["clave"], grupos["anio"] - 1])
    grupos["precio_dic"] = diciembre.reindex(llave_actual).to_numpy()
    grupos["precio_dic_previo"] = diciembre.reindex(llave_previa).to_numpy()

    en_periodo = grupos["anio"].between(ANIO_INICIO, ANIO_FIN)
    incompleto = en_periodo & ~grupos["anio_completo"]
    sin_previo = en_periodo & grupos["anio_completo"] & grupos["precio_dic_previo"].isna()
    validos = en_periodo & ~incompleto & ~sin_previo

    def ejemplos(mascara):
        """Los casos de una máscara como "clave año" (por ejemplo, "AAPL 2026"), para el reporte."""
        return [f"{clave} {anio}"
                for clave, anio in zip(grupos.loc[mascara, "clave"], grupos.loc[mascara, "anio"])]

    excluir(fuente, f"años fuera del periodo {ANIO_INICIO}-{ANIO_FIN} "
                    f"(clave y año, {ANIO_FIN + 1} está incompleto)", ejemplos(~en_periodo))
    excluir(fuente, "años incompletos, sin sus 12 meses (clave y año)", ejemplos(incompleto))
    excluir(fuente, "años sin precio de diciembre del año anterior para "
                    "comparar (clave y año)", ejemplos(sin_previo))

    resultado = grupos[validos].copy()
    resultado["rendimiento_pct"] = (resultado["precio_dic"]
                                    / resultado["precio_dic_previo"] - 1) * 100
    return resultado[["clave", "anio", "rendimiento_pct"]].reset_index(drop=True)


# ----------------------------------------------------------------------
# Rendimientos mensuales (desde el 26/11/2026, fase M2 del análisis mensual)
# ----------------------------------------------------------------------
def mensuales_de_precios(precios, validos):
    """Rendimiento de cada mes: precio del mes contra el del mes anterior.

    precios: columnas clave, fecha (día 1 de cada mes) y precio.
    validos: columnas clave y anio, los años que ya quedaron en la tabla anual
    (con sus 12 meses y el diciembre anterior). Solo se calculan los meses de
    esos años, así que cada año tiene exactamente 12 y enero se compara contra
    el diciembre anterior.
    Devuelve clave, anio, mes ("2001-01") y rendimiento_pct.
    """
    precios = precios[["clave", "fecha", "precio"]]
    validos = validos[["clave", "anio"]].drop_duplicates()
    meses = precios.assign(anio=precios["fecha"].dt.year).merge(validos, on=["clave", "anio"])
    anterior = precios.set_index(["clave", "fecha"])["precio"]
    llave_previa = pd.MultiIndex.from_arrays([meses["clave"],
                                              meses["fecha"] - pd.DateOffset(months=1)])
    meses["precio_previo"] = anterior.reindex(llave_previa).to_numpy()
    meses["rendimiento_pct"] = (meses["precio"] / meses["precio_previo"] - 1) * 100
    meses["mes"] = meses["fecha"].dt.strftime("%Y-%m")
    return meses[["clave", "anio", "mes", "rendimiento_pct"]].reset_index(drop=True)


def juntar_meses(mensual, columna="rendimiento_pct"):
    """Rendimiento de cada año juntando sus meses: (1 + r1) × … × (1 + r12) − 1.

    Ejemplo: si un año sube 10 % en enero y baja 10 % en febrero (y los demás
    meses no cambia), el año da 1.10 × 0.90 − 1 = −1 %. Con precios, juntar
    los 12 meses da exactamente diciembre contra diciembre anterior.
    Devuelve clave, anio, el rendimiento del año (en la misma columna) y meses.
    """
    factor = (1 + mensual[columna] / 100).groupby([mensual["clave"], mensual["anio"]])
    anual = (factor.prod() - 1) * 100
    return pd.DataFrame({columna: anual, "meses": factor.size()}).reset_index()
