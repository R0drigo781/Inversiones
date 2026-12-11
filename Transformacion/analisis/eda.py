"""
Análisis exploratorio de datos (EDA) y gráficas de apoyo para el reporte.

Tablas:
  - Estadísticas por categoría del rendimiento real anual (media, mediana,
    desviación, mínimo, cuartiles, máximo).
  - Cómo le fue a cada inversión en los años de crisis (2008, 2020, 2022).
  - Valores extremos (más de 300 % en un año), que se revisaron a mano.
  - Revisión de calidad de la tabla que se analiza (nulos y repetidos).

Gráficas PNG en data/analisis/graficas/ (las interactivas van en el
tablero). Colores de la paleta validada del proyecto: azul para una sola
serie, rojo-gris-azul para los mapas de calor y colores fijos por serie.
"""
import matplotlib

matplotlib.use("Agg")  # dibuja sin abrir ventanas
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import FuncFormatter

from herramientas import CARPETA_GRAFICAS, CARPETA_PROYECTO, MONTO_INICIAL

ANIOS_CRISIS = {2008: "crisis financiera mundial", 2020: "pandemia de COVID-19",
                2022: "inflación alta y subida de tasas"}
LIMITE_EXTREMO = 300
NOMBRES_CATEGORIA = {
    "segura": "Seguras (CETES y bonos de gobierno)",
    "otro": "Oro y bonos de empresas",
    "indice": "Bolsas (índices)",
    "empresa": "Empresas individuales",
    "cripto": "Bitcoin",
}

# Paleta validada (modo claro): superficie, textos y series en orden fijo.
SUPERFICIE = "#fcfcfb"
TEXTO = "#0b0b0b"
TEXTO_2 = "#52514e"
REJILLA = "#e4e3df"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
DIVERGENTE = LinearSegmentedColormap.from_list(
    "rojo_gris_azul", ["#a32b2b", "#e34948", "#f0efec", "#2a78d6", "#184f95"])


# ----------------------------------------------------------------------
# Tablas
# ----------------------------------------------------------------------
def descriptivas(tabla):
    """Estadísticas del rendimiento real anual por categoría."""
    grupos = tabla.groupby("categoria")["rendimiento_real_pct"]
    resumen = pd.DataFrame({
        "inversiones": tabla.groupby("categoria")["clave"].nunique(),
        "datos_anuales": grupos.size(),
        "media_pct": grupos.mean(),
        "mediana_pct": grupos.median(),
        "desviacion_pct": grupos.std(),
        "minimo_pct": grupos.min(),
        "cuartil_25_pct": grupos.quantile(0.25),
        "cuartil_75_pct": grupos.quantile(0.75),
        "maximo_pct": grupos.max(),
        "pct_anios_con_perdida": grupos.apply(lambda r: (r < 0).mean() * 100),
    }).reset_index()
    resumen.insert(1, "descripcion", resumen["categoria"].map(NOMBRES_CATEGORIA))
    return resumen.round(2)


def anios_de_crisis(tabla, claves):
    """Rendimiento real de las inversiones principales en los años de crisis."""
    datos = tabla[tabla["clave"].isin(claves) & tabla["anio"].isin(ANIOS_CRISIS)]
    ancha = datos.pivot(index=["clave", "inversion"], columns="anio",
                        values="rendimiento_real_pct").round(2)
    ancha.columns = [f"real_{a}_pct" for a in ancha.columns]
    orden = {c: i for i, c in enumerate(claves)}
    return ancha.reset_index().sort_values("clave", key=lambda s: s.map(orden)).reset_index(drop=True)


def extremos(tabla):
    """Años con más de 300 % de ganancia (en su moneda o ya en pesos reales)."""
    raros = tabla[(tabla["rendimiento_original_pct"] > LIMITE_EXTREMO)
                  | (tabla["rendimiento_real_pct"] > LIMITE_EXTREMO)]
    return (raros[["anio", "clave", "inversion", "categoria", "rendimiento_original_pct",
                   "rendimiento_real_pct"]]
            .sort_values("rendimiento_real_pct", ascending=False).round(2).reset_index(drop=True))


def calidad(tabla):
    """Nulos y repetidos en la tabla que se analiza (debe dar cero)."""
    columnas = ["anio", "clave", "rendimiento_real_pct", "rendimiento_pesos_pct",
                "cetes_28_pct", "inflacion_pct", "diferencia_vs_cetes_pct"]
    return {
        "filas": len(tabla),
        "nulos_en_columnas_clave": int(tabla[columnas].isna().sum().sum()),
        "repetidos_por_anio_y_clave": int(tabla.duplicated(["anio", "clave"]).sum()),
    }


# ----------------------------------------------------------------------
# Gráficas
# ----------------------------------------------------------------------
def estilo(ax, titulo, subtitulo=None):
    """Aplica el estilo común: fondo claro, rejilla tenue, sin bordes de más."""
    ax.set_facecolor(SUPERFICIE)
    ax.figure.set_facecolor(SUPERFICIE)
    for lado in ["top", "right"]:
        ax.spines[lado].set_visible(False)
    for lado in ["left", "bottom"]:
        ax.spines[lado].set_color(REJILLA)
    ax.tick_params(colors=TEXTO_2, labelsize=10)
    ax.set_title(titulo, loc="left", fontsize=14, color=TEXTO, pad=24 if subtitulo else 12,
                 fontweight="bold")
    if subtitulo:
        ax.text(0, 1.02, subtitulo, transform=ax.transAxes, fontsize=10, color=TEXTO_2)


def guardar_figura(fig, nombre):
    """Guarda la figura en data/analisis/graficas/<nombre>.png."""
    ruta = CARPETA_GRAFICAS / f"{nombre}.png"
    fig.savefig(ruta, dpi=150, bbox_inches="tight", facecolor=SUPERFICIE)
    plt.close(fig)
    print(f"   Gráfica: {ruta.relative_to(CARPETA_PROYECTO)}")
    return ruta


def grafica_distribucion(tabla):
    """Histograma de los rendimientos reales anuales de las empresas."""
    datos = tabla.loc[tabla["categoria"] == "empresa", "rendimiento_real_pct"]
    fuera = int((datos > 200).sum())
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.hist(datos.clip(-100, 200), bins=np.arange(-100, 205, 10), color=SERIES[0],
            edgecolor=SUPERFICIE, linewidth=2)
    ax.axvline(0, color=TEXTO_2, linewidth=1, linestyle="--")
    ax.set_xlabel("Ganancia real en un año (%)", color=TEXTO_2)
    ax.set_ylabel("Cantidad de casos (empresa y año)", color=TEXTO_2)
    ax.grid(axis="y", color=REJILLA, linewidth=0.8)
    ax.set_axisbelow(True)
    estilo(ax, "¿Cuánto ganan o pierden las empresas en un año?",
           f"Rendimiento real en pesos, {len(datos):,} casos. {fuera} casos de más de 200 % "
           "se juntaron en la última barra.")
    return guardar_figura(fig, "distribucion_rendimientos")


def grafica_cajas(tabla):
    """Caja de bigotes del rendimiento real por categoría."""
    orden = [c for c in NOMBRES_CATEGORIA if c in set(tabla["categoria"])]
    datos = [tabla.loc[tabla["categoria"] == c, "rendimiento_real_pct"] for c in orden]
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.boxplot(datos, vert=False, widths=0.5, showfliers=False, patch_artist=True,
               boxprops={"facecolor": "#b7d3f6", "edgecolor": SERIES[0]},
               medianprops={"color": "#184f95", "linewidth": 2},
               whiskerprops={"color": SERIES[0]}, capprops={"color": SERIES[0]})
    ax.set_yticks(range(1, len(orden) + 1), [NOMBRES_CATEGORIA[c] for c in orden])
    ax.axvline(0, color=TEXTO_2, linewidth=1, linestyle="--")
    ax.invert_yaxis()
    ax.set_xlabel("Ganancia real en un año (%)", color=TEXTO_2)
    ax.grid(axis="x", color=REJILLA, linewidth=0.8)
    ax.set_axisbelow(True)
    estilo(ax, "Entre más ancha la caja, más sube y baja",
           "La raya oscura es el año típico. Sin valores extremos.")
    return guardar_figura(fig, "cajas_por_categoria")


def grafica_mapa(matriz, nombre, titulo, subtitulo,
                 etiquetas=("Contrarias", "Sin relación", "Juntas")):
    """Mapa de calor con la escala rojo-gris-azul de -1 a 1 y el valor en cada cuadro.

    etiquetas: textos de la barra de color para -1, 0 y 1.
    """
    alto = max(4, 0.45 * len(matriz) + 1.5)
    ancho = max(6, 0.6 * len(matriz.columns) + 4)
    fig, ax = plt.subplots(figsize=(ancho, alto))
    imagen = ax.imshow(matriz.to_numpy(dtype=float), cmap=DIVERGENTE, vmin=-1, vmax=1,
                       aspect="auto")
    ax.set_xticks(range(len(matriz.columns)), matriz.columns, rotation=40, ha="right")
    ax.set_yticks(range(len(matriz.index)), matriz.index)
    for (i, j), valor in np.ndenumerate(matriz.to_numpy(dtype=float)):
        if not np.isnan(valor):
            texto = f"{valor:.1f}".replace("-0.0", "0.0")  # sin "-0.0"
            ax.text(j, i, texto, ha="center", va="center", fontsize=8,
                    color="white" if abs(valor) >= 0.6 else TEXTO)
    barra = fig.colorbar(imagen, ax=ax, fraction=0.03, pad=0.02)
    barra.set_ticks([-1, 0, 1], labels=list(etiquetas))
    barra.ax.tick_params(labelsize=9, colors=TEXTO_2)
    barra.outline.set_visible(False)
    estilo(ax, titulo, subtitulo)
    for lado in ax.spines.values():
        lado.set_visible(False)
    return guardar_figura(fig, nombre)


def grafica_crecimiento(crecimiento, claves):
    """Líneas de cuánto valdrían $10,000 en las inversiones principales."""
    fig, ax = plt.subplots(figsize=(9, 5))
    finales = []
    for color, clave in zip(SERIES, claves):
        serie = crecimiento[crecimiento["clave"] == clave]
        ax.plot(serie["anio"], serie["valor_real"], color=color, linewidth=2,
                label=serie["inversion"].iloc[0])
        finales.append((serie["anio"].iloc[-1], serie["valor_real"].iloc[-1]))
    # Etiquetas del valor final: se separan si quedan muy juntas para que no se encimen.
    separacion = 0.045 * max(v for _, v in finales)
    posiciones = []
    for anio, valor in sorted(finales, key=lambda f: f[1]):
        y = max(valor, posiciones[-1] + separacion) if posiciones else valor
        posiciones.append(y)
        ax.annotate(f"${valor:,.0f}", (anio, valor), xytext=(anio + 0.4, y),
                    textcoords="data", va="center", fontsize=9, color=TEXTO,
                    annotation_clip=False)
    ax.axhline(MONTO_INICIAL, color=TEXTO_2, linewidth=1, linestyle="--")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax.grid(axis="y", color=REJILLA, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=9, labelcolor=TEXTO, loc="upper left")
    estilo(ax, "¿Cuánto valdrían hoy $10,000 invertidos a finales de 2000?",
           "En pesos y sin inflación (poder de compra del año 2000). Bitcoin no se incluye "
           "porque empieza en 2014.")
    return guardar_figura(fig, "crecimiento_10000")
