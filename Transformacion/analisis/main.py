"""
PASO 3 DEL PROYECTO: ANÁLISIS
=============================
Punto de entrada: lee los datos limpios de data/limpio/, calcula las medidas
de ganancia, volatilidad y riesgo de pérdida, arma los tres tops, los mapas de calor, el análisis
exploratorio y las conclusiones, y guarda todo en data/analisis/.

Desde el 26/11/2026 (fase M3, análisis mensual): la ganancia se mide con
rendimientos_anuales.csv y el riesgo (volatilidad, riesgo de pérdida, caída máxima,
meses con pérdida y peor mes) y los mapas de calor con rendimientos_mensuales.csv.

Organización:
  main.py           -> ejecuta el análisis en orden y hace las comprobaciones
  herramientas.py   -> rutas, lectura, guardado y reglas generales
  metricas.py       -> ganancia, volatilidad, riesgo de pérdida, caída máxima,
                       ventaja contra CETES
  tops.py           -> Top 1, Top 2, Top 3 y semáforo
  correlaciones.py  -> mapas de calor y su traducción a palabras
  eda.py            -> estadísticas, años de crisis, extremos y gráficas
  comprobaciones.py -> 11 revisiones de que los resultados tengan sentido
  conclusiones.py   -> frases automáticas (conclusiones.json)
  reporte.py        -> reporte_analisis.md
  tablas.py         -> tablas en Excel fáciles de leer (data/analisis/tablas/)

Resultados (data/analisis/):
  datos/      -> para los programas (tablero y MongoDB):
                 metricas_inversiones.csv, top1_ganancia_riesgo.csv,
                 top2_seguridad.csv, top3_empresas.csv, crecimiento_10000.csv,
                 correlaciones_inversiones.csv,
                 correlaciones_factores.csv, estadisticas_por_categoria.csv,
                 anios_de_crisis.csv, valores_extremos.csv y conclusiones.json
  para personas: reporte_analisis.md, graficas/*.png y tablas/*.xlsx

Sin canastas (desde el 23/11/2026): antes se armaban "canastas" con el promedio de
las empresas que HOY están en cada índice. Salían infladas por el sesgo de
supervivencia (faltan las que quebraron), así que se quitaron. Para hablar de la
bolsa de un país se usan los índices oficiales de la OCDE.

Termina con el código 0 si se escribieron los resultados y con 1 si faltan los
datos limpios (el lanzador del .exe usa ese código). Si una comprobación falla,
se avisa en pantalla pero los resultados sí se guardan (código 0).

Antes de correrlo, desde la carpeta del proyecto:
  1. python extraccion/main.py
  2. python Transformacion/limpieza/main.py
  3. python Transformacion/analisis/main.py
"""
import sys

import eda
from comprobaciones import Resultados, revisar_todo
from conclusiones import armar_conclusiones
from correlaciones import mapa_factores, mapa_inversiones
from herramientas import (CARPETA_ANALISIS, DatosFaltantes, avisos, guardados, guardar,
                          guardar_json, leer_limpio)
from metricas import calcular_metricas, crecimiento
from reporte import escribir_reporte
from tablas import escribir_tablas
from tops import armar_tops

# Inversiones principales para la gráfica de crecimiento y los años de crisis.
PRINCIPALES = ["cetes_28", "sp500", "bolsa_mexico", "oro", "bono_tesoro_10a_usa",
               "bonos_empresas_usa"]
CRISIS = ["cetes_28", "tbill_3m_usa", "bono_tesoro_10a_usa", "sp500", "bolsa_mexico",
          "bolsa_usa", "bolsa_reino_unido", "bolsa_alemania", "bolsa_zona_euro",
          "bolsa_japon", "bonos_empresas_usa", "oro", "bitcoin"]
# Columnas que el análisis necesita de cada tabla limpia (fallo temprano, 28/11/2026): si
# la limpieza cambiara su formato, se detiene al leer y dice cuál falta.
COLUMNAS_ANUALES = ["anio", "clave", "inversion", "categoria", "tipo", "pais", "sector",
                    "indice", "moneda", "rendimiento_original_pct", "inflacion_pct",
                    "rendimiento_real_pct", "cetes_28_pct", "diferencia_vs_cetes_pct"]
COLUMNAS_MENSUALES = ["anio", "mes", "clave", "rendimiento_real_pct"]
COLUMNAS_INDICADORES = ["mes", "variacion_dolar_pct", "inflacion_pct"]


def titulo(texto):
    """Imprime el nombre del paso que se va a ejecutar."""
    print(f"\n-> {texto}")


def mostrar_resumen(top1, top2, top3):
    """Imprime los archivos guardados, los 3 primeros de cada top y si hubo avisos."""
    print("\n" + "=" * 62)
    print("RESUMEN DEL ANÁLISIS")
    print("=" * 62)
    for nombre, filas in guardados:
        print(f"  {nombre:<30} {filas:>7} filas")
    for nombre, top in [("Top 1 (mejor relación entre ganancia y riesgo)", top1),
                        ("Top 2 (seguridad)", top2), ("Top 3 (empresas)", top3)]:
        print(f"\n  {nombre}:")
        for _, fila in top.head(3).iterrows():
            print(f"    {fila['lugar']}. {fila['inversion']} {fila['aviso']}")
    print("\n" + ("Todas las comprobaciones salieron bien." if not avisos
                  else f"Hay {len(avisos)} avisos: revisa los mensajes de arriba."))
    print(f"Los archivos están en: {CARPETA_ANALISIS}")


def main():
    """Ejecuta todo el análisis en orden. Devuelve 0 (bien) o 1 (faltan datos)."""
    print("Analizando inversiones...")
    try:
        titulo("Datos limpios")
        tabla = leer_limpio("rendimientos_anuales", COLUMNAS_ANUALES)
        mensual = leer_limpio("rendimientos_mensuales", COLUMNAS_MENSUALES)
        indicadores_mes = leer_limpio("apoyo/indicadores_mensuales", COLUMNAS_INDICADORES)
    except DatosFaltantes as error:
        print(f"   Problema: {error}")
        print("\nEl análisis no se completó.")
        return 1

    titulo("Medidas: ganancia por año; volatilidad y riesgo de pérdida por mes")
    metricas, tipico = calcular_metricas(tabla, mensual)
    print(f"   Riesgo de pérdida típico (mediana, medido por mes): {tipico:.2f} %.")
    guardar(crecimiento(tabla), "crecimiento_10000")

    titulo("Tops y semáforo")
    top1, top2, top3, metricas = armar_tops(metricas, tipico)
    guardar(metricas, "metricas_inversiones")
    guardar(top1, "top1_ganancia_riesgo")
    guardar(top2, "top2_seguridad")
    guardar(top3, "top3_empresas")

    titulo("Mapas de calor")
    matriz_a, largo_a = mapa_inversiones(mensual)
    matriz_b, largo_b = mapa_factores(mensual, indicadores_mes)
    guardar(largo_a.round(3), "correlaciones_inversiones")
    guardar(largo_b.round(3), "correlaciones_factores")

    titulo("Análisis exploratorio y gráficas")
    descriptivas = eda.descriptivas(tabla)
    crisis = eda.anios_de_crisis(tabla, CRISIS)
    extremos = eda.extremos(tabla)
    guardar(descriptivas, "estadisticas_por_categoria")
    guardar(crisis, "anios_de_crisis")
    guardar(extremos, "valores_extremos")
    eda.grafica_distribucion(tabla)
    eda.grafica_cajas(tabla)
    eda.grafica_crecimiento(crecimiento(tabla), PRINCIPALES)
    eda.grafica_mapa(matriz_a, "mapa_calor_inversiones", "¿Se mueven juntas?",
                     "Rendimiento real de cada mes, en pesos. Azul: juntas; rojo: al revés.")
    eda.grafica_mapa(matriz_b, "mapa_calor_factores", "¿Qué influye en las ganancias?",
                     "Azul: gana más cuando el factor sube; rojo: gana menos.",
                     ("Gana menos", "No influye", "Gana más"))

    titulo("Comprobaciones")
    textos = revisar_todo(Resultados(tabla, mensual, metricas, top1, top2))

    titulo("Conclusiones y reporte")
    conclusiones = armar_conclusiones(tabla, metricas, top1, top2, top3, largo_a, largo_b, mensual)
    guardar_json(conclusiones, "conclusiones")
    datos = {
        "metricas": metricas, "calidad": eda.calidad(tabla), "conclusiones": conclusiones,
        "riesgo_perdida_tipico": tipico, "top1": top1, "top2": top2, "top3": top3,
        "descriptivas": descriptivas, "crisis": crisis, "extremos": extremos,
        "comprobaciones": textos, "matriz_a": matriz_a, "matriz_b": matriz_b,
        "anios_periodo": int(tabla["anio"].nunique()),
        "filas_mensuales": len(mensual),
    }
    escribir_reporte(datos)

    titulo("Tablas en Excel para leer")
    escribir_tablas(datos)
    mostrar_resumen(top1, top2, top3)
    return 0


if __name__ == "__main__":
    sys.exit(main())
