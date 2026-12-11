"""
PASO 2 DEL ETL: LIMPIEZA Y TRANSFORMACIÓN
=========================================
Punto de entrada: lee los CSV crudos de data/crudo/, los limpia y guarda los
resultados en data/limpio/. Nunca modifica data/crudo/.

Organización:
  main.py          -> ejecuta la limpieza en orden
  herramientas.py  -> rutas, nulos, duplicados, números, rendimientos anuales
                      desde precios mensuales y registro para el reporte
  limpiadores/     -> un archivo por fuente: banxico_cetes, banxico_apoyo,
                      bce, damodaran, fred, ocde, wikipedia y yahoo, más
                      saltos_precio (corrige errores de escala de Yahoo:
                      peniques/libras y divisiones de acciones sin ajustar)
  unificar.py      -> calcula cada mes, junta los 12 meses en el año, pasa a
                      pesos, compara contra CETES y comprueba contra Damodaran.
                      Recibe todo lo limpio junto, con nombre (FuentesLimpias)
  reporte.py       -> escribe reporte_limpieza.md y resumen_limpieza.json

Resultados principales (data/limpio/, con subcarpetas apoyo, seguras y generales
como data/crudo/):
  - rendimientos_mensuales.csv (desde el 26/11/2026, análisis mensual): una fila
    por mes e inversión. Con ella el análisis mide el riesgo mes a mes.
  - rendimientos_anuales.csv: una fila por año e inversión, de 2001 al último
    año completo (el 25/11/2026: 2025; ver calcular_anio_fin() en herramientas.py).
    Cada año sale de juntar sus 12 meses (CETES: promedio de sus subastas).
  - empresas.csv: catálogo de empresas.
  - precios_mensuales_limpios.csv: precios mensuales de empresas, índices, bitcoin,
    S&P 500 y oro, ya corregidos. De ellos salen los rendimientos de cada mes.
  - comparacion_damodaran.csv: los 12 meses juntos contra el dato anual de
    Damodaran, que desde el 26/11/2026 solo sirve para comprobar.
  - correcciones_precios.csv: cada mes de Yahoo corregido por error de escala.
  - reporte_limpieza.md: qué se corrigió en cada fuente y por qué.
  - resumen_limpieza.json: lo mismo que el reporte, para MongoDB Atlas y el
    tablero (sección "Cómo se hizo").

Termina con el código 0 si todo salió bien y con 1 si faltan datos (el
lanzador del .exe usa ese código para no seguir con el análisis).

Antes de correrlo, desde la carpeta del proyecto:
  1. python extraccion/main.py
  2. python Transformacion/limpieza/main.py
"""
import sys

from herramientas import (ANIO_FIN, ANIO_INICIO, CARPETA_LIMPIO, MOTIVOS_ANIO_FIN,
                          DatosFaltantes, guardados, nota)
from limpiadores.banxico_apoyo import limpiar_apoyo
from limpiadores.banxico_cetes import limpiar_cetes
from limpiadores.bce import limpiar_divisas
from limpiadores.damodaran import limpiar_damodaran
from limpiadores.fred import limpiar_fred
from limpiadores.ocde import limpiar_ocde
from limpiadores.wikipedia import limpiar_wikipedia
from limpiadores.yahoo import limpiar_bitcoin, limpiar_empresas, limpiar_indices
from reporte import escribir_reporte, escribir_resumen
from unificar import FuentesLimpias, unificar, unir_precios


def titulo(texto):
    """Imprime el nombre del paso que se va a ejecutar."""
    print(f"\n-> {texto}")


def limpiar_fuentes():
    """Limpia cada fuente, en orden, y regresa todo junto, cada tabla con su nombre (FuentesLimpias)."""
    titulo("CETES (Banxico)")
    cetes, cetes_mes = limpiar_cetes()
    titulo("Dólar e inflación (Banxico)")
    indicadores, indicadores_mes = limpiar_apoyo()
    titulo("Damodaran (solo para comprobar)")
    damodaran = limpiar_damodaran()
    titulo("Tasas de EE.UU.: T-Bill, bono a 10 años y bonos de empresas (FRED)")
    fred_mes = limpiar_fred()
    titulo("Bolsas de 6 países (OCDE)")
    bolsa, bolsa_precios = limpiar_ocde()
    titulo("Empresas (Wikipedia)")
    catalogo = limpiar_wikipedia()
    titulo("Euro, libra y yen contra el peso (BCE)")
    divisas, divisas_mes = limpiar_divisas()
    titulo("Precios de empresas (Yahoo)")
    empresas, empresas_precios, fallidos = limpiar_empresas(catalogo)
    titulo("Bitcoin (Yahoo)")
    bitcoin, bitcoin_precios = limpiar_bitcoin()
    titulo("S&P 500 con dividendos y oro (Yahoo)")
    indices, indices_precios = limpiar_indices()
    return FuentesLimpias(
        cetes=cetes, cetes_mes=cetes_mes, indicadores=indicadores,
        indicadores_mes=indicadores_mes, damodaran=damodaran, fred_mes=fred_mes,
        indices=indices, indices_precios=indices_precios, bolsa=bolsa,
        bolsa_precios=bolsa_precios, bitcoin=bitcoin, bitcoin_precios=bitcoin_precios,
        empresas=empresas, empresas_precios=empresas_precios, divisas=divisas,
        divisas_mes=divisas_mes, catalogo=catalogo, fallidos=fallidos)


def mostrar_resumen(por_categoria):
    """Imprime los archivos guardados y cuántas inversiones quedaron de cada tipo."""
    print("\n" + "=" * 62)
    print("RESUMEN DE LA LIMPIEZA")
    print("=" * 62)
    for nombre, filas in guardados:
        print(f"  {nombre:<28} {filas:>8} filas")
    print("\nInversiones por categoría: "
          + ", ".join(f"{categoria}: {cuantas}" for categoria, cuantas in por_categoria.items()))
    print(f"Los archivos están en: {CARPETA_LIMPIO}")


def main():
    """Limpia cada fuente, las une y escribe el reporte. Devuelve 0 (bien) o 1 (faltan datos)."""
    print("Limpiando datos de inversiones...")
    print(f"Periodo de análisis: {ANIO_INICIO} a {ANIO_FIN} (solo años completos)")
    for motivo in MOTIVOS_ANIO_FIN:
        print(f"   {motivo}")
        nota("Tabla unificada", motivo)
    try:
        fuentes = limpiar_fuentes()
        titulo("Tablas unificadas en pesos: por mes y por año")
        tabla, _ = unificar(fuentes)
        titulo("Precios mensuales limpios")
        unir_precios(fuentes, set(tabla["clave"]))
    except DatosFaltantes as error:
        print(f"   Problema: {error}")
        print("\nLa limpieza no se completó.")
        return 1

    por_categoria = tabla.groupby("categoria")["clave"].nunique().to_dict()
    titulo("Reporte de limpieza")
    escribir_reporte(por_categoria)
    escribir_resumen(por_categoria)
    mostrar_resumen(por_categoria)
    return 0


if __name__ == "__main__":
    sys.exit(main())
