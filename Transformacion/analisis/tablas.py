"""
Tablas en Excel, fáciles de leer, en data/analisis/tablas/.

Cada tabla del reporte se guarda como su propio archivo .xlsx con:
  - título y una línea que explica cómo leerla,
  - encabezados en español sencillo, fijos al bajar, y filtros por columna,
  - porcentajes con "%", dinero con "$" y el semáforo pintado con su color,
  - los mapas de calor como tabla de colores (azul = juntas, rojo = al revés).

Los CSV de data/analisis/datos/ siguen siendo los datos completos para otros
programas (tablero, MongoDB); estas tablas son para que las lean personas.
"""
from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from conclusiones import COLOR_TOP1, COLOR_TOP2
from herramientas import AVISO_RESULTADOS, CARPETA_ANALISIS, CARPETA_PROYECTO

CARPETA_TABLAS = CARPETA_ANALISIS / "tablas"

# Formatos de número de Excel según el tipo de dato.
FORMATOS = {
    "pct": '0.0" %"',       # 27.48 -> 27.5 %
    "puntos": '+0.0" %";-0.0" %";0.0" %"',   # 6.72 -> +6.7 % (ganó de más que CETES, al año)
    "dinero": '"$"#,##0',
    "num": "0.00",
    "entero": "0",
    "texto": "@",
}
# Colores (paleta del proyecto): encabezado azul, semáforo con tonos suaves.
AZUL = "2A78D6"
COLOR_ZONA = {
    "La mejor zona": "D7F0DA",
    "Gana, pero asusta": "FCEBC2",
    "No convino": "F8D4D4",
    "Segura pero lenta": "E9E8E4",
}
NOMBRE_CATEGORIA = {
    "segura": "Segura", "otro": "Oro / bonos de empresas",
    "indice": "Bolsa (índice)",
    "empresa": "Empresa", "cripto": "Criptomoneda",
}

# Columnas de cada tabla: (columna del DataFrame, encabezado, formato)
COLUMNAS_TOP = {
    "lugar": ("Lugar", "entero"),
    "inversion": ("Inversión", "texto"),
    "categoria": ("Tipo", "texto"),
    "pais": ("País", "texto"),
    "sector": ("Sector", "texto"),
    "ganancia_anual_real_pct": ("Ganancia al año (real)", "pct"),
    "volatilidad_pct": ("Volatilidad (cuánto sube y baja, medida mes a mes)", "pct"),
    "riesgo_perdida_pct": ("Riesgo de pérdida (qué tan fuerte cae, medido mes a mes)", "pct"),
    "riesgo_perdida_usado_pct": ("Riesgo de pérdida usado para ordenar", "pct"),
    # Sin "puntos" (27/11/2026: es lenguaje técnico).
    "ventaja_vs_cetes_pct": ("Ganó de más que CETES (% al año)", "puntos"),
    "ganancia_por_riesgo": ("Relación entre ganancia y riesgo", "num"),
    "puntaje_final": ("Puntaje final de seguridad", "num"),
    "puntaje_seguridad": ("Puntaje antes de confianza", "num"),
    "confianza": ("Confianza por años", "pct100"),
    "valor_final_10000": ("$10,000 se volvieron", "dinero"),
    "pct_meses_con_perdida": ("Meses con pérdida", "pct"),
    "peor_mes_pct": ("Peor mes", "pct"),
    "peor_mes": ("Cuándo fue el peor mes", "texto"),
    "pct_anios_con_perdida": ("Años con pérdida", "pct"),
    "peor_anio_pct": ("Peor año", "pct"),
    "caida_maxima_pct": ("Caída máxima", "pct"),
    "anios_gano_a_cetes": ("Años que le ganó a CETES", "entero"),
    "anios_historia": ("Años de datos", "entero"),
    "primer_anio": ("Desde", "entero"),
    "ultimo_anio": ("Hasta", "entero"),
    "aviso": ("Aviso", "texto"),
    "zona_nombre": ("Semáforo", "texto"),
    "zona_mensaje": ("Qué significa", "texto"),
}


def estilo_titulo(hoja, titulo, explicacion, columnas):
    """Escribe el título (fila 1) y la explicación (fila 2) de la tabla."""
    hoja["A1"] = titulo
    hoja["A1"].font = Font(size=14, bold=True)
    hoja["A2"] = explicacion
    hoja["A2"].font = Font(italic=True, color="52514E")
    hoja["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    hoja.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max(columnas, 1))
    hoja.row_dimensions[2].height = 45


def estilo_encabezado(hoja, fila, columnas):
    """Encabezado azul con letra blanca, ajustado al texto."""
    for c in range(1, columnas + 1):
        celda = hoja.cell(row=fila, column=c)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=AZUL)
        celda.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    hoja.row_dimensions[fila].height = 45


def anchos(hoja, encabezados, valores):
    """Ajusta el ancho de cada columna a su contenido (con un límite)."""
    for c, encabezado in enumerate(encabezados, start=1):
        largo = max([len(str(v)) for v in valores[c - 1]] + [len(encabezado) // 2 + 4, 8])
        hoja.column_dimensions[get_column_letter(c)].width = min(largo + 2, 48)


def guardar_libro(libro, nombre):
    """Guarda el libro en data/analisis/tablas/<nombre>.xlsx."""
    ruta = CARPETA_TABLAS / f"{nombre}.xlsx"
    libro.save(ruta)
    print(f"   Tabla: {ruta.relative_to(CARPETA_PROYECTO)}")


def tabla_simple(df, columnas, nombre, titulo, explicacion):
    """Escribe una tabla con formato. columnas: {columna: (encabezado, formato)}."""
    columnas = {c: v for c, v in columnas.items() if c in df.columns}
    df = df[list(columnas)].copy()
    if "categoria" in df:
        df["categoria"] = df["categoria"].map(NOMBRE_CATEGORIA).fillna(df["categoria"])

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Tabla"
    estilo_titulo(hoja, titulo, f"{explicacion}  {AVISO_RESULTADOS}", len(columnas))
    fila_enc = 4
    encabezados = [enc for enc, _ in columnas.values()]
    for c, enc in enumerate(encabezados, start=1):
        hoja.cell(row=fila_enc, column=c, value=enc)
    estilo_encabezado(hoja, fila_enc, len(columnas))

    for r, fila in enumerate(df.itertuples(index=False), start=fila_enc + 1):
        for c, (valor, (_, formato)) in enumerate(zip(fila, columnas.values()), start=1):
            if valor != valor:  # NaN -> celda vacía
                valor = None
            if formato == "pct100" and valor is not None:
                valor = valor * 100  # confianza 0.5 -> 50 %
            celda = hoja.cell(row=r, column=c, value=valor)
            celda.number_format = FORMATOS["pct" if formato == "pct100" else formato]
            if formato == "texto" and isinstance(valor, str) and valor in COLOR_ZONA:
                celda.fill = PatternFill("solid", fgColor=COLOR_ZONA[valor])

    # Encabezado fijo y, al moverse a la derecha, la columna del nombre también.
    nombre_col = list(columnas).index("inversion") + 2 if "inversion" in columnas else 1
    hoja.freeze_panes = hoja.cell(row=fila_enc + 1, column=nombre_col)
    ultima = get_column_letter(len(columnas))
    hoja.auto_filter.ref = f"A{fila_enc}:{ultima}{fila_enc + len(df)}"
    anchos(hoja, encabezados, [df[c].tolist()[:200] for c in columnas])
    guardar_libro(libro, nombre)


def tabla_matriz(matriz, nombre, titulo, explicacion, anios):
    """Escribe un mapa de calor como tabla con colores rojo-gris-azul de -1 a 1.

    anios es cuántos años tiene el periodo (25 de 2001 a 2025, es decir, 300 meses), para
    la nota.
    """
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Mapa de calor"
    columnas = len(matriz.columns) + 1
    estilo_titulo(hoja, titulo, explicacion, columnas)
    fila_enc = 4
    hoja.cell(row=fila_enc, column=1, value="")
    for c, nombre_col in enumerate(matriz.columns, start=2):
        hoja.cell(row=fila_enc, column=c, value=nombre_col)
    estilo_encabezado(hoja, fila_enc, columnas)
    hoja.row_dimensions[fila_enc].height = 60

    for r, (nombre_fila, valores) in enumerate(matriz.iterrows(), start=fila_enc + 1):
        hoja.cell(row=r, column=1, value=nombre_fila).font = Font(bold=True)
        for c, valor in enumerate(valores, start=2):
            celda = hoja.cell(row=r, column=c, value=None if valor != valor else round(float(valor), 2))
            celda.number_format = "0.00"
            celda.alignment = Alignment(horizontal="center")
    rango = (f"B{fila_enc + 1}:{get_column_letter(columnas)}{fila_enc + len(matriz)}")
    hoja.conditional_formatting.add(rango, ColorScaleRule(
        start_type="num", start_value=-1, start_color="E34948",
        mid_type="num", mid_value=0, mid_color="F0EFEC",
        end_type="num", end_value=1, end_color="5598E7"))
    hoja.column_dimensions["A"].width = 30
    for c in range(2, columnas + 1):
        hoja.column_dimensions[get_column_letter(c)].width = 14
    hoja.freeze_panes = hoja.cell(row=fila_enc + 1, column=2)
    nota = fila_enc + len(matriz) + 2
    hoja.cell(row=nota, column=1, value="Cómo leerlo: 1 = siempre se mueven juntas (azul), "
              "0 = sin relación (gris), -1 = cuando una sube la otra baja (rojo). Son a lo más "
              f"{anios * 12} meses ({anios} años): relaciones orientativas, no prueban "
              "causa.").font = Font(italic=True)
    guardar_libro(libro, nombre)


def escribir_tablas(datos):
    """Escribe todas las tablas. datos: el mismo diccionario que usa el reporte."""
    CARPETA_TABLAS.mkdir(parents=True, exist_ok=True)
    top1, top2, top3 = datos["top1"], datos["top2"], datos["top3"]
    tops = [
        ("01_top1_mejor_relacion_ganancia_riesgo", top1,
         "Top 1: mejor relación entre ganancia y riesgo",
         "Ordenado por 'Relación entre ganancia y riesgo': lo que ganó de más que CETES al año, "
         "dividido entre su riesgo de pérdida (qué tan fuerte cae en sus meses malos). "
         "Mientras más alto, mejor. CETES 28 = 0. "
         f"{COLOR_TOP1} Entran todas las inversiones; las de menos de 10 "
         "años llevan aviso porque pueden ser suerte, y su riesgo de pérdida se mezcla con el "
         "típico.",
         ["lugar", "inversion", "categoria", "pais", "ganancia_por_riesgo",
          "ganancia_anual_real_pct", "riesgo_perdida_pct", "riesgo_perdida_usado_pct",
          "volatilidad_pct", "ventaja_vs_cetes_pct", "valor_final_10000",
          "anios_historia", "primer_anio", "ultimo_anio", "aviso", "zona_nombre", "zona_mensaje"]),
        ("02_top1_sin_empresas_individuales", top1[top1["categoria"] != "empresa"],
         "Top 1 sin empresas individuales",
         "Lo mismo que el Top 1, pero solo CETES, bonos, bolsas (índices oficiales), oro y "
         "bitcoin. El lugar es el que ocupan en el Top 1 completo.",
         ["lugar", "inversion", "categoria", "ganancia_por_riesgo", "ganancia_anual_real_pct",
          "riesgo_perdida_pct", "volatilidad_pct", "ventaja_vs_cetes_pct", "valor_final_10000", "peor_mes_pct",
          "caida_maxima_pct", "anios_historia", "zona_nombre", "zona_mensaje"]),
        ("03_top2_seguridad", top2,
         "Top 2: mayor seguridad",
         "Puntaje de 0 a 100 (100 = la más segura), medido mes a mes: sube y baja poco, casi "
         "nunca pierde, su peor mes no es tan malo y no cae mucho. Luego se multiplica por la "
         f"confianza: años de datos ÷ 10 (con 10 años o más, 100 %). {COLOR_TOP2}",
         ["lugar", "inversion", "categoria", "pais", "puntaje_final", "puntaje_seguridad",
          "confianza", "anios_historia", "volatilidad_pct", "pct_meses_con_perdida", "peor_mes_pct",
          "caida_maxima_pct", "ganancia_anual_real_pct", "zona_nombre"]),
        ("04_top3_empresas_mayor_ganancia", top3,
         "Top 3: empresas con mayor ganancia",
         "Ganancia promedio de cada año, en pesos y sin inflación. Entran todas las empresas sin "
         "importar sus años; fíjate en 'Años de datos': con pocos años el resultado puede ser suerte.",
         ["lugar", "inversion", "pais", "sector", "ganancia_anual_real_pct", "valor_final_10000",
          "volatilidad_pct", "peor_mes_pct", "anios_gano_a_cetes", "anios_historia", "primer_anio",
          "aviso", "zona_nombre"]),
    ]
    for nombre, df, titulo, explicacion, cols in tops:
        tabla_simple(df, {c: COLUMNAS_TOP[c] for c in cols}, nombre, titulo, explicacion)

    tabla_simple(datos["descriptivas"], {
        "descripcion": ("Tipo de inversión", "texto"), "inversiones": ("Inversiones", "entero"),
        "datos_anuales": ("Datos (inversión y año)", "entero"),
        "media_pct": ("Promedio", "pct"), "mediana_pct": ("Año típico (mediana)", "pct"),
        "desviacion_pct": ("Cuánto sube y baja", "pct"), "minimo_pct": ("Peor caso", "pct"),
        "cuartil_25_pct": ("1 de cada 4 años, menos de", "pct"),
        "cuartil_75_pct": ("1 de cada 4 años, más de", "pct"),
        "maximo_pct": ("Mejor caso", "pct"), "pct_anios_con_perdida": ("Años con pérdida", "pct"),
    }, "05_estadisticas_por_tipo", "Ganancia real de un año, por tipo de inversión",
        "Resumen de todos los años de cada tipo, en pesos y sin inflación.")

    crisis = datos["crisis"]
    nombres_crisis = {"real_2008_pct": "2008 (crisis financiera)",
                      "real_2020_pct": "2020 (pandemia)", "real_2022_pct": "2022 (inflación alta)"}
    tabla_simple(crisis, {"inversion": ("Inversión", "texto"),
                          **{c: (nombres_crisis.get(c, c), "pct")
                             for c in crisis.columns if c.startswith("real_")}},
                 "06_anios_de_crisis", "¿Cómo les fue en los años de crisis?",
                 "Ganancia o pérdida real en pesos en cada año de crisis.")

    tabla_simple(datos["extremos"], {
        "anio": ("Año", "entero"), "inversion": ("Inversión", "texto"),
        "categoria": ("Tipo", "texto"),
        "rendimiento_original_pct": ("Ganancia en su moneda", "pct"),
        "rendimiento_real_pct": ("Ganancia real en pesos", "pct"),
    }, "07_valores_extremos", "Años con más de 300 % de ganancia",
        "Se revisaron uno por uno y son movimientos reales (por ejemplo, Tesla en 2020). Los "
        "errores de precio de Yahoo se corrigieron en la limpieza.")

    tabla_matriz(datos["matriz_a"], "08_mapa_se_mueven_juntas", "¿Se mueven juntas?",
                 "Relación entre la ganancia real de cada mes de cada pareja de inversiones.",
                 datos["anios_periodo"])
    tabla_matriz(datos["matriz_b"], "09_mapa_que_influye_en_las_ganancias",
                 "¿Qué influye en las ganancias?",
                 "Relación de cada inversión, mes a mes, con la subida del dólar, la inflación "
                 "de México y la tasa de CETES. Azul: gana más cuando el factor sube; rojo: gana "
                 "menos.",
                 datos["anios_periodo"])
