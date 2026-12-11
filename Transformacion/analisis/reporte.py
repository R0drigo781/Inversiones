"""
Escribe data/analisis/reporte_analisis.md: evidencia del análisis exploratorio
y de los resultados, en español sencillo, con tablas y gráficas de apoyo.
"""
from datetime import date

from herramientas import (ANIOS_CONFIANZA, AVISO_RESULTADOS, CARPETA_ANALISIS,
                          LUGARES_TABLERO)
from conclusiones import COLOR_TOP1, COLOR_TOP2
from tops import MARGEN_CETES, RIESGO_SEGURA

NOMBRES_COLUMNAS = {
    "lugar": "Lugar", "inversion": "Inversión", "categoria": "Tipo",
    "ganancia_anual_real_pct": "Ganancia anual real (%)", "volatilidad_pct": "Volatilidad (%)",
    "riesgo_perdida_pct": "Riesgo de pérdida (%)",
    "riesgo_perdida_usado_pct": "Riesgo de pérdida usado (%)",
    "ventaja_vs_cetes_pct": "Ventaja vs CETES (puntos)",
    "ganancia_por_riesgo": "Ganancia por punto de riesgo de pérdida",
    "puntaje_final": "Puntaje final", "puntaje_seguridad": "Puntaje de seguridad",
    "confianza": "Confianza", "valor_final_10000": "$10,000 se volvieron",
    "pct_anios_con_perdida": "Años con pérdida (%)", "caida_maxima_pct": "Caída máxima (%)",
    "pct_meses_con_perdida": "Meses con pérdida (%)", "peor_mes_pct": "Peor mes (%)",
    "anios_historia": "Años", "aviso": "Aviso", "zona": "Semáforo",
}


def tabla_md(df, columnas):
    """Convierte columnas de un DataFrame en una tabla Markdown."""
    df = df.copy()
    if "zona_icono" in df:
        df["zona"] = df["zona_icono"] + " " + df["zona_nombre"]
    if "valor_final_10000" in columnas:
        df["valor_final_10000"] = df["valor_final_10000"].map(lambda v: f"${v:,.0f}")
    encabezado = [NOMBRES_COLUMNAS.get(c, c) for c in columnas]
    lineas = ["| " + " | ".join(encabezado) + " |", "|" + "---|" * len(columnas)]
    for _, fila in df[columnas].iterrows():
        celdas = ["" if (isinstance(v, float) and v != v) else
                  (f"{v:,.2f}" if isinstance(v, float) else str(v)) for v in fila]
        lineas.append("| " + " | ".join(celdas) + " |")
    return lineas + [""]


def imagen(nombre, texto):
    """Línea Markdown con una gráfica de data/analisis/graficas/."""
    return [f"![{texto}](graficas/{nombre}.png)", ""]


def escribir_reporte(datos):
    """Escribe el reporte. datos: diccionario con todos los resultados del análisis."""
    calidad, conclusiones = datos["calidad"], datos["conclusiones"]
    por_categoria = datos["metricas"]["categoria"].value_counts()
    lineas = [
        "# Reporte de análisis: inversiones con mayor ganancia y menor riesgo",
        "",
        f"Generado el {date.today():%d/%m/%Y}. Todo se mide **en pesos y descontando la "
        f"inflación**, comparado contra **CETES a 28 días** en los mismos años.",
        "",
        f"> {AVISO_RESULTADOS}",
        "",
        "> 📊 **Las tablas de este reporte, completas y más fáciles de leer, están en Excel en "
        "la carpeta `tablas/`** (con filtros, colores y encabezados claros).",
        "",
        "## 1. Datos analizados",
        "",
        f"- Filas de rendimientos anuales: **{calidad['filas']:,}** (de `data/limpio/"
        "rendimientos_anuales.csv`), para la ganancia.",
        f"- Filas de rendimientos mensuales: **{datos['filas_mensuales']:,}** (de `data/limpio/"
        "rendimientos_mensuales.csv`), para el riesgo.",
        f"- Valores vacíos en columnas clave: **{calidad['nulos_en_columnas_clave']}**. "
        f"Filas repetidas por año e inversión: **{calidad['repetidos_por_anio_y_clave']}**.",
        "- Inversiones analizadas: " + ", ".join(f"{c}: **{n}**" for c, n in por_categoria.items()) + ".",
        "",
        "## 2. Cómo se mide cada inversión",
        "",
        "| Medida | Cálculo | En palabras |",
        "|---|---|---|",
        "| Ganancia | Promedio geométrico del rendimiento real: (∏(1+r))^(1/n) − 1 | Cuánto creció el dinero cada año en promedio |",
        "| Volatilidad | Desviación estándar del rendimiento real mensual × √12 | Qué tanto sube y baja, medido mes a mes y llevado a un año (las subidas grandes también la aumentan) |",
        "| Riesgo de pérdida | √(Σ pérdida² ÷ (meses − 1)) × √12; los meses con ganancia cuentan como 0 | Qué tan fuerte cae en sus meses malos |",
        "| Ventaja vs CETES | Ganancia de la inversión − ganancia de CETES 28 en los mismos años | Cuánto más ganó que en CETES |",
        "| Ganancia por punto de riesgo de pérdida | Ventaja vs CETES ÷ riesgo de pérdida (con menos de 10 años, mezclado con el típico) | Cuánto ganas de más por cada punto de susto |",
        "| Caída máxima | Mayor caída desde un punto alto del valor acumulado mes a mes | Lo más que llegó a perder antes de recuperarse |",
        "| Puntaje de seguridad | Promedio de percentiles de volatilidad, meses con pérdida, peor mes y caída máxima | 100 = la más segura |",
        f"| Confianza | mínimo(meses, {ANIOS_CONFIANZA * 12}) ÷ {ANIOS_CONFIANZA * 12} (= años ÷ {ANIOS_CONFIANZA}) | Con menos de {ANIOS_CONFIANZA} años se confía menos |",
        "",
        "**Decisiones y por qué:**",
        "",
        "- Se usa el promedio geométrico y no el simple: con +100 % y luego −50 % el promedio "
        "simple dice +25 %, pero en realidad el dinero quedó igual.",
        "- La ganancia se mide por año y el riesgo por mes: juntar los 12 meses da lo mismo que "
        "el año (se comprobó en la limpieza), pero con cerca de 300 meses en lugar de 25 años se "
        "ven las caídas dentro del año. Las medidas mensuales se multiplican por √12 para "
        "llevarlas a un año.",
        "- Volatilidad: qué tanto sube y baja (desviación estándar de los meses × √12). Los meses "
        "muy buenos también la suben.",
        "- Riesgo de pérdida: qué tan fuerte cae en sus meses malos (semidesviación contra 0 × "
        "√12: los meses con ganancia cuentan como 0). Las subidas no lo aumentan.",
        "- La ganancia por punto de riesgo de pérdida es una variante del índice de Sortino: "
        "ventaja sobre CETES ÷ riesgo de pérdida. Se mide contra 0 (perder dinero) y no contra "
        "CETES, porque en los otros plazos de CETES daría casi cero y los pondría en primer "
        "lugar sin razón.",
        f"- Con menos de {ANIOS_CONFIANZA} años, el riesgo de pérdida se mezcla con el típico "
        f"({datos['riesgo_perdida_tipico']:.2f} %, la mediana de todas): "
        f"(años × el propio + ({ANIOS_CONFIANZA} − años) × el típico) ÷ {ANIOS_CONFIANZA}. Así "
        "una inversión que nunca perdió en pocos años no queda dividida entre cero.",
        f"- Semáforo: ⚫ *Segura pero lenta* si su volatilidad es de {RIESGO_SEGURA} % o menos y "
        f"le ganó a CETES por menos de {MARGEN_CETES} punto; "
        f"🔴 *No convino* si le ganó a CETES por menos de {MARGEN_CETES} punto al año; "
        f"🟢 *La mejor zona* si le ganó y su riesgo de pérdida es menor o igual al típico "
        f"({datos['riesgo_perdida_tipico']:.1f} %); 🟡 *Gana, pero asusta* si le ganó con "
        "riesgo de pérdida mayor.",
        "- Sin canastas: no se promedian las empresas actuales de cada índice, porque eso "
        "infla el resultado (sesgo de supervivencia). Para cada bolsa se usa su índice oficial "
        "de la OCDE (ver Limitaciones).",
        "",
    ]
    lineas += [f"## 3. Top 1: mejor relación entre ganancia y riesgo (primeros {LUGARES_TABLERO})", "",
          COLOR_TOP1, ""]
    lineas += tabla_md(datos["top1"].head(LUGARES_TABLERO),
                  ["lugar", "inversion", "categoria", "ganancia_anual_real_pct",
                   "riesgo_perdida_pct", "volatilidad_pct",
                   "ventaja_vs_cetes_pct", "ganancia_por_riesgo", "anios_historia", "aviso", "zona"])
    no_empresas = datos["top1"][datos["top1"]["categoria"] != "empresa"]
    lineas += ["**Sin contar empresas individuales** (CETES, bonos, bolsas, oro y bitcoin):", ""]
    lineas += tabla_md(no_empresas.head(LUGARES_TABLERO),
                  ["lugar", "inversion", "ganancia_anual_real_pct", "riesgo_perdida_pct",
                   "volatilidad_pct", "ventaja_vs_cetes_pct", "ganancia_por_riesgo",
                   "valor_final_10000", "zona"])
    lineas += [f"## 4. Top 2: mayor seguridad (primeros {LUGARES_TABLERO})", "", COLOR_TOP2, ""]
    lineas += tabla_md(datos["top2"].head(LUGARES_TABLERO),
                  ["lugar", "inversion", "categoria", "puntaje_final", "puntaje_seguridad",
                   "confianza", "volatilidad_pct", "pct_meses_con_perdida", "caida_maxima_pct",
                   "anios_historia", "zona"])
    lineas += [f"## 5. Top 3: empresas con mayor ganancia (primeros {LUGARES_TABLERO})", ""]
    lineas += tabla_md(datos["top3"].head(LUGARES_TABLERO),
                  ["lugar", "inversion", "ganancia_anual_real_pct", "volatilidad_pct",
                   "valor_final_10000", "anios_historia", "aviso", "zona"])
    lineas += ["Las listas completas están en `datos/top1_ganancia_riesgo.csv`, "
          "`datos/top2_seguridad.csv` y `datos/top3_empresas.csv`.", ""]

    lineas += ["## 6. Análisis exploratorio", "", "**Rendimiento real anual por tipo de inversión**", ""]
    lineas += tabla_md(datos["descriptivas"],
                  ["descripcion", "inversiones", "datos_anuales", "media_pct", "mediana_pct",
                   "desviacion_pct", "minimo_pct", "cuartil_25_pct", "cuartil_75_pct",
                   "maximo_pct", "pct_anios_con_perdida"])
    lineas += imagen("distribucion_rendimientos", "Distribución de rendimientos de empresas")
    lineas += imagen("cajas_por_categoria", "Rendimiento por tipo de inversión")
    lineas += imagen("crecimiento_10000", "Crecimiento de $10,000")
    lineas += ["**Años de crisis** (rendimiento real en pesos, %)", ""]
    crisis = datos["crisis"]
    lineas += tabla_md(crisis, ["inversion"] + [c for c in crisis.columns if c.startswith("real_")])
    lineas += ["**Valores extremos** (más de 300 % en un año). Se revisaron y son movimientos reales "
          "(por ejemplo, Tesla en 2020 o Carvana en 2023); los errores de escala de Yahoo ya "
          "se corrigieron en la limpieza.", ""]
    lineas += tabla_md(datos["extremos"].head(15),
                  ["anio", "inversion", "categoria", "rendimiento_original_pct",
                   "rendimiento_real_pct"])

    lineas += ["## 7. Relaciones entre inversiones (mapas de calor)", ""]
    lineas += imagen("mapa_calor_inversiones", "¿Se mueven juntas?")
    lineas += ["**Se mueven juntas:**", ""] + [f"- {t}" for t in conclusiones["mapa_calor"]["se_mueven_juntas"]]
    lineas += ["", "**Se mueven al revés:**", ""] + [f"- {t}" for t in conclusiones["mapa_calor"]["se_mueven_contrarias"]]
    if conclusiones["mapa_calor"].get("nota_contrarias"):
        lineas += ["", conclusiones["mapa_calor"]["nota_contrarias"]]
    lineas += [""] + imagen("mapa_calor_factores", "¿Qué influye en las ganancias?")
    lineas += [f"- {t}" for t in conclusiones["mapa_calor"]["factores"]] + ["", conclusiones["mapa_calor"]["como_leerlo"], ""]
    lineas += ["Se calculó Pearson y, como comprobación, Spearman (en `datos/correlaciones_*.csv`), "
          "con los rendimientos de cada mes (al menos 96 meses en común).", ""]

    lineas += ["## 8. Comprobaciones", ""] + [f"- {t}" for t in datos["comprobaciones"]] + [""]
    lineas += ["## 9. Conclusiones", ""] + [f"- {t}" for t in conclusiones["respuesta_principal"] + conclusiones["hallazgos"]]
    lineas += ["", "## 10. Limitaciones", ""] + [f"- {t}" for t in conclusiones["limitaciones"]]
    lineas += ["", "## 11. Consideraciones éticas", ""] + [f"- {t}" for t in conclusiones["consideraciones_eticas"]]
    lineas += ["", f"> {AVISO_RESULTADOS}", ""]

    ruta = CARPETA_ANALISIS / "reporte_analisis.md"
    ruta.write_text("\n".join(lineas), encoding="utf-8")
    print(f"   Reporte escrito en: {ruta}")
