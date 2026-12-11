"""
Herramientas comunes del análisis.

Rutas, lectura de los CSV limpios, guardado de resultados, constantes de las
reglas del análisis y avisos de validación. Sigue las mismas reglas que
Transformacion/limpieza/herramientas.py: las rutas parten de la ubicación del programa, no
de la carpeta desde donde se ejecuta el comando.
"""
import json
import sys
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")  # evita caracteres raros en la consola

# ----------------------------------------------------------------------
# Rutas
# ----------------------------------------------------------------------
if getattr(sys, "frozen", False):
    CARPETA_PROYECTO = Path(sys.executable).resolve().parent
else:
    CARPETA_PROYECTO = Path(__file__).resolve().parents[2]  # Transformacion/<etapa>/ -> proyecto
CARPETA_LIMPIO = CARPETA_PROYECTO / "data" / "limpio"
CARPETA_ANALISIS = CARPETA_PROYECTO / "data" / "analisis"
# datos/: CSV y conclusiones.json, para los programas (tablero y MongoDB).
# graficas/, tablas/ y reporte_analisis.md: para que los lea una persona.
CARPETA_DATOS = CARPETA_ANALISIS / "datos"
CARPETA_GRAFICAS = CARPETA_ANALISIS / "graficas"
CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
CARPETA_GRAFICAS.mkdir(parents=True, exist_ok=True)

# ----------------------------------------------------------------------
# Reglas del análisis
# ----------------------------------------------------------------------
REFERENCIA = "cetes_28"   # inversión casi sin riesgo contra la que se compara todo
MONTO_INICIAL = 10_000    # pesos que se "invierten" en la gráfica de crecimiento
ANIOS_CONFIANZA = 10      # con 10 años o más se confía al 100 % en el resultado
# Lo mismo en meses (26/11/2026, análisis mensual). Como la tabla mensual solo trae
# años completos, 120 meses son exactamente 10 años.
MESES_POR_ANIO = 12
MESES_CONFIANZA = ANIOS_CONFIANZA * MESES_POR_ANIO
LUGARES_TABLERO = 10      # lugares de cada top que se muestran en el tablero
# Plazos de CETES casi idénticos a CETES 28: se omiten en los mapas de calor
# para que no se llenen de cuadros repetidos (sí están en las métricas y tops).
CETES_REPETIDOS = {"cetes_91", "cetes_182", "cetes_364"}
AVISO_RESULTADOS = ("Resultados basados en el pasado; no garantizan el futuro ni "
                    "son recomendación de inversión.")

# Archivos guardados, para el resumen final: (nombre, filas)
guardados = []
# Avisos de validación, para el resumen final.
avisos = []


class DatosFaltantes(Exception):
    """Falta un archivo limpio: hay que ejecutar antes la limpieza."""


def leer_limpio(nombre, columnas=()):
    """Lee data/limpio/<nombre>.csv (la tabla final está en la raíz de data/limpio/).

    columnas: las que necesita el análisis. Si el archivo no existe, viene vacío o le falta
    alguna, se detiene aquí con DatosFaltantes, antes de calcular nada (fallo temprano,
    28/11/2026).
    """
    ruta = CARPETA_LIMPIO / f"{nombre}.csv"
    if not ruta.exists():
        raise DatosFaltantes(f"No existe {ruta.relative_to(CARPETA_PROYECTO)}. "
                             "Ejecuta primero: python Transformacion/limpieza/main.py")
    df = pd.read_csv(ruta, encoding="utf-8-sig")
    faltan = [columna for columna in columnas if columna not in df.columns]
    if df.empty or faltan:
        problema = "está vacío" if df.empty else f"no tiene las columnas {', '.join(faltan)}"
        raise DatosFaltantes(f"{ruta.relative_to(CARPETA_PROYECTO)} {problema}. Vuelve a "
                             "correr: python Transformacion/limpieza/main.py")
    print(f"   Leído: {ruta.relative_to(CARPETA_PROYECTO)} ({len(df)} filas)")
    return df


def guardar(df, nombre):
    """Guarda un resultado en data/analisis/datos/<nombre>.csv con acentos para Excel."""
    ruta = CARPETA_DATOS / f"{nombre}.csv"
    df.to_csv(ruta, index=False, encoding="utf-8-sig")
    print(f"   Guardado: {ruta.relative_to(CARPETA_PROYECTO)} ({len(df)} filas)")
    guardados.append((nombre, len(df)))


def guardar_json(datos, nombre):
    """Guarda un diccionario en data/analisis/datos/<nombre>.json (por ejemplo, las conclusiones)."""
    ruta = CARPETA_DATOS / f"{nombre}.json"
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"   Guardado: {ruta.relative_to(CARPETA_PROYECTO)}")


def comprobar(condicion, texto_bien, texto_mal):
    """Imprime el resultado de una comprobación y guarda el aviso si falla."""
    if condicion:
        print(f"   OK: {texto_bien}")
    else:
        print(f"   AVISO: {texto_mal}")
        avisos.append(texto_mal)
    return condicion
