"""
Sección 2. Ganancia contra riesgo de pérdida: la gráfica que responde la pregunta del proyecto.

Cada punto es una inversión: hacia la derecha cae más en sus meses
malos (riesgo de pérdida, medido mes a mes desde el 26/11/2026) y hacia arriba ganó más al año (ganancia real). Las
mejores están arriba a la izquierda. El color es el semáforo. Dos líneas sirven
de guía:
  - horizontal: lo que ganó CETES 28 (abajo de ella, no convino arriesgarse),
  - vertical: el riesgo de pérdida típico (la mediana de todas).

Desde el 24/11/2026 el eje horizontal es el riesgo de pérdida y no la
volatilidad (qué tanto sube y baja), igual que el Top 1 y el semáforo. Se
dibuja el riesgo de pérdida observado. Con menos de 10 años, el Top 1 usa un
valor mezclado con el típico; esa mezcla acerca el valor a la línea vertical
sin cruzarla, así que el color siempre coincide con el lado de la línea. Al
pasar el mouse se ve también la volatilidad y, si aplica, el valor usado.

Con la volatilidad había 27 inversiones de más de 100 % que aplastaban la
gráfica y se ocultaban con un interruptor. El riesgo de pérdida más alto es de
unos 52 %, así que ya se muestran todas.

Las empresas se dibujan chicas y el resto (CETES, bonos, oro, bolsas y
bitcoin) más grande, para que se distingan entre 922 empresas.
"""
import plotly.express as px
import streamlit as st

from datos import tabla
from estilo import COLOR_ZONA, ZONAS, estilo_grafica, pct, tipo_sencillo

ANIOS_CONFIANZA = 10  # igual que en Transformacion/analisis/herramientas.py
# Inversiones que llevan su nombre escrito en la gráfica (si están visibles).
CON_ETIQUETA = {"cetes_28": "CETES 28", "oro": "Oro", "sp500": "S&P 500",
                "bolsa_mexico": "Bolsa México", "bitcoin": "Bitcoin"}

metricas = tabla("metricas_inversiones")
metricas["tipo"] = metricas["categoria"].map(tipo_sencillo)
metricas["dibujo"] = metricas["categoria"].map(lambda c: 1 if c == "empresa" else 4)
metricas["nota_ajuste"] = [
    (f"<br>Tiene pocos años: para ordenar se usó {usado:.1f} %" if anios < ANIOS_CONFIANZA
     else "")
    for anios, usado in zip(metricas["anios_historia"], metricas["riesgo_perdida_usado_pct"])]
cetes = metricas.set_index("clave").loc["cetes_28", "ganancia_anual_real_pct"]
tipico = metricas["riesgo_perdida_pct"].median()

st.title("🎯 ¿Cuáles ganan más arriesgando menos?")
st.markdown(
    "**Cada punto es una inversión.** Hacia la **derecha** cae más en sus meses "
    "malos (asusta más); hacia **arriba** ganó más al año, ya sin inflación. "
    "**Las mejores están arriba a la izquierda.** Pasa el mouse sobre un punto para ver su nombre.")

# --- Controles --------------------------------------------------------
tipos = sorted(metricas["tipo"].unique())
elegidos = st.multiselect("Tipos de inversión", tipos, default=tipos,
                          placeholder="Elige al menos un tipo")

vista = metricas[metricas["tipo"].isin(elegidos)]
if vista.empty:
    st.info("Elige al menos un tipo de inversión para ver la gráfica.")
    st.stop()

# --- Gráfica ----------------------------------------------------------
fig = px.scatter(
    vista, x="riesgo_perdida_pct", y="ganancia_anual_real_pct", color="zona_nombre",
    size="dibujo", size_max=13, color_discrete_map=COLOR_ZONA,
    category_orders={"zona_nombre": ZONAS}, hover_name="inversion",
    custom_data=["tipo", "anios_historia", "ventaja_vs_cetes_pct", "valor_final_10000",
                 "volatilidad_pct", "nota_ajuste"],
    labels={"riesgo_perdida_pct": "Riesgo de pérdida: qué tan fuerte cae en sus meses malos (%)",
            "ganancia_anual_real_pct": "Ganancia al año, sin inflación (%)",
            "zona_nombre": ""})
fig.update_traces(
    marker=dict(opacity=0.75, line=dict(width=0.5, color="white")),
    hovertemplate=("<b>%{hovertext}</b><br>%{customdata[0]}<br>"
                   "Ganancia: %{y:.1f} % al año<br>Riesgo de pérdida: %{x:.1f} %"
                   "%{customdata[5]}<br>"
                   "Volatilidad (sube y baja): %{customdata[4]:.1f} %<br>"
                   # Sin "puntos" (27/11/2026: es lenguaje técnico).
                   "Contra CETES: %{customdata[2]:+.1f} % al año<br>"
                   "$10,000 se volvieron $%{customdata[3]:,.0f}<br>"
                   "Años de historia: %{customdata[1]}<extra></extra>"))
fig.add_hline(y=cetes, line_dash="dash", line_color="#555",
              annotation_text=f"Lo que ganó CETES 28: {pct(cetes)}",
              annotation_position="bottom right")
fig.add_vline(x=tipico, line_dash="dot", line_color="#999",
              annotation_text=f"Riesgo de pérdida típico: {pct(tipico)}",
              annotation_position="top")
fig.add_annotation(x=0.01, y=0.98, xref="paper", yref="paper", showarrow=False,
                   # "cae menos" (27/11/2026): antes "asusta menos", parecido al
                   # nombre viejo del Top 1.
                   xanchor="left", text="✅ Gana más y cae menos",
                   font=dict(color=COLOR_ZONA["La mejor zona"], size=14))
for _, fila in vista[vista["clave"].isin(CON_ETIQUETA)].iterrows():
    fig.add_annotation(x=fila["riesgo_perdida_pct"], y=fila["ganancia_anual_real_pct"],
                       text=CON_ETIQUETA[fila["clave"]], showarrow=True, arrowhead=0,
                       ax=25, ay=-20, font=dict(size=12), bgcolor="rgba(255,255,255,0.8)")
st.plotly_chart(estilo_grafica(fig, alto=620), width="stretch")

st.caption(f"Se muestran {len(vista):,} de {len(metricas):,} inversiones.")

# --- Cómo leerla ------------------------------------------------------
with st.expander("📖 ¿Cómo leer esta gráfica?", expanded=True):
    st.markdown(
        f"- **Arriba de la línea punteada horizontal** están las que ganaron más que CETES "
        f"({pct(cetes)} al año). Abajo, no valió la pena arriesgarse.\n"
        f"- **A la izquierda de la línea vertical** están las que, en sus meses malos, cayeron "
        f"menos que la inversión típica (riesgo de pérdida de {pct(tipico)}).\n"
        "- Por eso, **la esquina de arriba a la izquierda** es la mejor zona: ganan más "
        "arriesgando menos.\n"
        "- Al pasar el mouse sobre un punto también ves su *volatilidad* (qué tanto sube y "
        "baja).\n"
        "- Los **puntos grandes** son CETES, bonos, oro, bolsas y bitcoin; "
        "los **chicos** son empresas.")
