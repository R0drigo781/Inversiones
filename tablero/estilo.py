"""
Estilo compartido del tablero: colores, nombres sencillos, formatos y pie de página.

Los colores siguen la paleta del proyecto. El semáforo usa verde,
amarillo y rojo de esa paleta; "Segura pero lenta" (⚫) usa gris para que se
vea sobre el fondo blanco de las gráficas.
"""
import streamlit as st

AZUL = "#2a78d6"
GRIS_TEXTO = "#5f6368"
FUENTE = "Segoe UI, Arial, sans-serif"

# Semáforo, en el orden en que se explica
ZONAS = ["La mejor zona", "Gana, pero asusta", "No convino", "Segura pero lenta"]
COLOR_ZONA = {"La mejor zona": "#1baf7a", "Gana, pero asusta": "#eda100",
              "No convino": "#e34948", "Segura pero lenta": "#8a8f98"}
ICONO_ZONA = {"La mejor zona": "🟢", "Gana, pero asusta": "🟡",
              "No convino": "🔴", "Segura pero lenta": "⚫"}

# Colores para varias series (en este orden) y el gris de CETES, que siempre es la referencia
CATEGORICOS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6",
               "#e34948"]
GRIS_CETES = "#8a8f98"
# Escala divergente de los mapas de calor: -1 rojo, 0 gris claro, +1 azul
ESCALA_DIVERGENTE = [[0.0, "#e34948"], [0.5, "#f0efec"], [1.0, AZUL]]

# Nombres sencillos de la columna "categoria"
TIPOS = {"empresa": "Empresa", "segura": "Segura (CETES y bonos)",
         "indice": "Bolsa (índice)", "otro": "Oro o bonos de empresas",
         "cripto": "Criptomoneda"}

CITA = ("Datos: Yahoo Finance, uso académico; Banco de México, Banco Central Europeo, "
        "FRED (Reserva Federal de St. Louis), OCDE, Wikipedia y Damodaran (NYU Stern).")

# Tarjetas (st.metric), desde el 27/11/2026: "Años que le ganó a CETES" se
# cortaba con "…" en pantallas de 1400 px. Streamlit 1.63 no trae una opción para esto, así que va con
# CSS (app.py lo pone en todas las páginas; un st.html solo con <style> no ocupa espacio):
#   1. El título pasa al siguiente renglón en lugar de cortarse.
#   2. Las tarjetas de un mismo renglón miden lo mismo (manda la más alta) y el número queda
#      abajo, alineado con el de las demás. Solo en columnas que tienen una sola tarjeta.
# Se probó en Edge a 1400, 1700 y 1920 px (ficha, sección 4 y sección 7). Usa los
# data-testid de Streamlit 1.63; si se actualiza Streamlit, revisarlo con ver_paginas.py, que
# avisa si un título se corta o si las tarjetas de un renglón quedan de distinto alto.
ESTILO_TARJETAS = """<style>
[data-testid="stMetricLabel"] [data-testid="stMarkdownContainer"],
[data-testid="stMetricLabel"] [data-testid="stMarkdownContainer"] p {
  white-space: normal;
  overflow: visible;
  text-overflow: clip;
}
[data-testid="stColumn"]:has(> [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:only-child > [data-testid="stMetric"]) > [data-testid="stVerticalBlock"] {
  height: 100%;
}
[data-testid="stElementContainer"]:only-child:has(> [data-testid="stMetric"]) {
  flex: 1 1 auto;
}
[data-testid="stElementContainer"]:only-child > [data-testid="stMetric"] {
  height: 100%;
  display: flex;
  flex-direction: column;
}
[data-testid="stElementContainer"]:only-child > [data-testid="stMetric"] > div {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
</style>"""

# Título de cada top: es el nombre de su pestaña en la sección 3 y el texto de sus vínculos.
# El Top 1 se llama así desde el 26/11/2026 (antes "Gana más, asusta menos"): es una relación.
TITULOS_TOP = {"top1": "🏆 Top 1 · Mejor relación entre ganancia y riesgo",
               "top2": "🛡️ Top 2 · Las más seguras",
               "top3": "🚀 Top 3 · Empresas que más ganaron"}
PAGINA_TOPS = "paginas/tops.py"


def pct(valor, decimales=1):
    """12.345 -> '12.3 %'."""
    return f"{valor:,.{decimales}f} %"


def dinero(valor):
    """1007791.58 -> '$1,007,792'."""
    return f"${valor:,.0f}"


def contra_cetes(valor):
    """6.72 -> '6.7 % más que CETES'; -3.2 -> '3.2 % menos que CETES'.

    Es la diferencia entre las dos ganancias al año (oro 8.9 % − CETES 2.2 % = 6.7). En
    finanzas se dice "puntos", pero (desde el 27/11/2026) esa palabra no se usa fuera de
    la sección 7: con $10,000, el oro dio $670 más que CETES en un año, el 6.7 % del dinero.
    """
    return f"{abs(valor):.1f} % {'más' if valor >= 0 else 'menos'} que CETES"


MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]


def nombre_mes(mes):
    """'2002-07' -> 'julio de 2002' (26/11/2026, análisis mensual). Si no viene, ''."""
    if not isinstance(mes, str) or "-" not in mes:
        return ""
    anio, numero = mes.split("-")[:2]
    return f"{MESES[int(numero) - 1]} de {anio}"


def tipo_sencillo(categoria):
    """Nombre sencillo de una categoría ('otro' -> 'Oro o bonos de empresas')."""
    return TIPOS.get(categoria, categoria)


def estilo_grafica(fig, alto=None):
    """Aplica a una figura de Plotly el estilo común del tablero."""
    fig.update_layout(font=dict(family=FUENTE, size=13), plot_bgcolor="white",
                      paper_bgcolor="white", margin=dict(l=10, r=10, t=30, b=10),
                      legend=dict(title_text="", orientation="h", y=-0.15),
                      hoverlabel=dict(font_family=FUENTE))
    fig.update_xaxes(showgrid=True, gridcolor="#ececec", zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor="#ececec", zeroline=False)
    if alto:
        fig.update_layout(height=alto)
    return fig


def explicar_columnas(descripciones):
    """Recuadro arriba de una tabla: qué significa cada columna, en palabras sencillas.

    descripciones: lista de (nombre de la columna, explicación), en el orden de la tabla.
    Se reparte en dos columnas para que no ocupe tanto espacio.
    """
    with st.container(border=True):
        st.markdown("**📖 Qué significa cada columna**")
        mitad = (len(descripciones) + 1) // 2
        for columna, parte in zip(st.columns(2), (descripciones[:mitad], descripciones[mitad:])):
            # r"\$": "$10,000" junto con otro "$" se leería como fórmula
            columna.markdown("\n".join(f"- **{nombre}:** {texto}" for nombre, texto in parte)
                             .replace("$", r"\$"))


def enlace_top(clave, texto=None, donde=st):
    """Vínculo que abre la sección 3 directamente en la pestaña de ese top.

    Desde el 24/11/2026, donde se menciona un top se puede
    dar clic para ir a él. El vínculo agrega ?top=top1 (o top2, top3) a la dirección y
    tops.py abre esa pestaña. texto: lo que dice el vínculo (por defecto, el título del top).
    """
    donde.page_link(PAGINA_TOPS, label=texto or f"**{TITULOS_TOP[clave]}** →",
                    query_params={"top": clave})


def pie_de_pagina(aviso):
    """Aviso y cita que van al final de todas las páginas."""
    st.divider()
    st.caption(f"⚠️ {aviso}  \n📚 {CITA}")
