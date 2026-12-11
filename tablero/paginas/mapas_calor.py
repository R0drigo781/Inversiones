"""
Sección 5. Mapas de calor: ¿qué inversiones se mueven juntas? (lo pide la rúbrica)

Dos pestañas:
  A. Las 16 inversiones principales comparadas entre sí (correlaciones_inversiones).
  B. Las mismas 16 contra tres factores: la subida del dólar, la inflación en
     México y la tasa de CETES (correlaciones_factores).

Cada cuadro es la correlación de Pearson de los rendimientos reales de cada mes
(desde el 26/11/2026; antes, de cada año), de -1 a +1. Al pasar el mouse aparece la frase en palabras simples que se
calculó en el análisis (columna "frase", umbrales 0.7 / 0.4 / -0.4).
Esta página solo usa palabras sencillas: el detalle técnico (Pearson,
Spearman y los cortes) está en la sección 7 (como_se_hizo.py).
Revisión visual del 27/11/2026: se quitó el recuadro "¿Por qué la inflación casi no se
relaciona con la Bolsa de México?" y el aviso final invita a investigar más; "Las que más se
mueven al revés" muestra las más contrarias aunque sean débiles (con una nota), y los textos
dicen "mes" porque los mapas se calculan con meses.

Las explicaciones ("cómo leerlo" y los ejemplos) salen de conclusiones.json,
así que no hay números escritos a mano: si cambian los datos, cambian solas.
"""
import plotly.graph_objects as go
import streamlit as st

from datos import conclusiones, periodo, tabla
from estilo import ESCALA_DIVERGENTE, estilo_grafica

# Desde el 26/11/2026 el mapa B compara cada MES (indicadores_mensuales.csv).
FACTORES = {
    "Subida del dólar": "cuánto subió (o bajó) el dólar contra el peso ese mes",
    "Inflación en México": "cuánto subieron los precios en México ese mes",
    "Tasa de CETES": "cuánto pagaba CETES 28 ese mes",
}


def mapa(z, x, y, textos_hover, alto):
    """Dibuja un mapa de calor con la escala rojo-gris-azul fija de -1 a +1."""
    fig = go.Figure(go.Heatmap(
        z=z, x=x, y=y, zmin=-1, zmax=1, colorscale=ESCALA_DIVERGENTE,
        text=[[("" if v != v else f"{v:.2f}") for v in fila] for fila in z],  # v != v: vacío
        texttemplate="%{text}", textfont=dict(size=11), customdata=textos_hover,
        hovertemplate="%{customdata}<extra></extra>", xgap=1, ygap=1,
        colorbar=dict(title="Relación", tickvals=[-1, -0.4, 0, 0.4, 0.7, 1],
                      ticktext=["-1 opuestas", "-0.4", "0 nada", "0.4", "0.7", "+1 juntas"])))
    fig = estilo_grafica(fig, alto=alto)
    fig.update_xaxes(showgrid=False, tickangle=-40, side="bottom")
    fig.update_yaxes(showgrid=False, autorange="reversed")
    return fig


def mayuscula(frase):
    """La frase con la primera letra en mayúscula, para que abra el texto de cada cuadro."""
    return frase[:1].upper() + frase[1:]


def meses_texto(fila):
    """"300 meses (25 años)". Desde el 26/11/2026 los mapas usan meses; si la base todavía
    tiene los datos por año (sin meses_en_comun), dice los años."""
    meses = fila.get("meses_en_comun")
    if meses is None or meses != meses:  # falta o es NaN
        return f"{int(fila['anios_en_comun'])} años"
    return f"{int(meses)} meses ({int(meses) // 12} años)"


c = conclusiones()["mapa_calor"]
inversiones = tabla("correlaciones_inversiones")
factores = tabla("correlaciones_factores")

st.title("🔥 ¿Qué inversiones se mueven juntas?")
st.markdown("Un **mapa de calor** es una tabla pintada: cada cuadro compara dos cosas y su color "
            "dice si, mes con mes, **suben y bajan al mismo tiempo**.")

# --- Cómo leerlo ------------------------------------------------------
with st.container(border=True):
    st.markdown("#### 📖 Cómo leerlo")
    st.markdown("🟦 **Azul fuerte** (cerca de +1): suben y bajan juntas.  \n"
                "⬜ **Gris** (cerca de 0): no tienen que ver una con la otra.  \n"
                "🟥 **Rojo** (cerca de -1): cuando una sube, la otra suele bajar.")
    ejemplos = c["se_mueven_juntas"][:1] + c["se_mueven_contrarias"][:1]
    st.markdown("**Ejemplos reales:**  \n" + "  \n".join(f"• {e}" for e in ejemplos))
    st.markdown(f"💡 **¿Para qué sirve?** {c['como_leerlo'].split('. ')[-1]}")
    st.caption("Pasa el mouse sobre un cuadro para leer qué significa en palabras.")

pestana_a, pestana_b = st.tabs(["🔀 A · Inversiones entre sí",
                                "💱 B · Contra el dólar, la inflación y CETES"])

# --- Mapa A -----------------------------------------------------------
with pestana_a:
    st.markdown("Cada fila y cada columna es una inversión. El cuadro donde se cruzan dice "
                "si esas dos suelen subir y bajar juntas.")
    orden = list(dict.fromkeys(inversiones["inversion_a"]))  # mismo orden que el análisis
    filas = inversiones.set_index(["inversion_a", "inversion_b"])
    z, hover = [], []
    for a in orden:
        z.append([])
        hover.append([])
        for b in orden:
            if a == b or (a, b) not in filas.index:
                z[-1].append(float("nan"))
                hover[-1].append(f"<b>{a}</b>" + ("" if a == b else
                                 "<br>Sin datos suficientes en común para compararlas"))
                continue
            fila = filas.loc[(a, b)]
            z[-1].append(fila["pearson"])
            hover[-1].append(f"<b>{a}</b> y <b>{b}</b><br>{mayuscula(fila['frase'])} "
                             f"(relación de {fila['pearson']:.2f}).<br>"
                             f"Basado en {meses_texto(fila)} en común.")
    st.plotly_chart(mapa(z, orden, orden, hover, alto=720), width="stretch")

    col_juntas, col_contrarias = st.columns(2)
    with col_juntas:
        st.markdown("##### 🔵 Las que más se mueven juntas")
        st.markdown("\n".join(f"- {f}" for f in c["se_mueven_juntas"]))
    with col_contrarias:
        st.markdown("##### 🔴 Las que más se mueven al revés")
        # Desde el 27/11/2026 son las más contrarias aunque sean débiles;
        # la nota lo aclara. Antes solo las de -0.4 o menos, y con los meses salía vacía.
        if c["se_mueven_contrarias"]:
            st.markdown("\n".join(f"- {f}" for f in c["se_mueven_contrarias"]))
        else:
            st.markdown("Ninguna pareja se movió al revés en los meses estudiados.")
        if c.get("nota_contrarias"):
            st.caption(c["nota_contrarias"])

# --- Mapa B -----------------------------------------------------------
with pestana_b:
    st.markdown("Aquí cada inversión se compara con tres cosas que pasan en la economía. "
                "Azul: a la inversión **le va mejor** los meses en que ese factor sube. "
                "Rojo: **le va peor**.")
    st.markdown("\n".join(f"- **{f}**: {d}." for f, d in FACTORES.items()))
    nombres_factor = list(dict.fromkeys(factores["factor_nombre"]))
    orden_b = list(dict.fromkeys(factores["inversion"]))
    filas_b = factores.set_index(["inversion", "factor_nombre"])
    z, hover = [], []
    for inv in orden_b:
        z.append([])
        hover.append([])
        for f in nombres_factor:
            if (inv, f) not in filas_b.index:
                z[-1].append(float("nan"))
                hover[-1].append(f"<b>{inv}</b> frente a <b>{f}</b><br>Sin datos suficientes")
                continue
            fila = filas_b.loc[(inv, f)]
            z[-1].append(fila["pearson"])
            hover[-1].append(f"<b>{inv}</b> frente a <b>{f}</b><br>{mayuscula(fila['frase'])} "
                             f"(relación de {fila['pearson']:.2f}).<br>"
                             f"Basado en {meses_texto(fila)}.")
    col_mapa, col_frases = st.columns([3, 2])
    col_mapa.plotly_chart(mapa(z, nombres_factor, orden_b, hover, alto=680), width="stretch")
    with col_frases:
        st.markdown("##### 📌 Lo más destacado")
        st.markdown("\n".join(f"- {f}" for f in c["factores"]))
    # El recuadro "🤔 ¿Por qué la inflación casi no se relaciona con la Bolsa de México?"
    # (24/11/2026) se quitó el 27/11/2026; en su lugar, el aviso de
    # abajo invita a investigar más la razón de cada relación.

# --- Advertencia -------------------------------------------------------
# Los años salen de los datos ("2001-2025").
anios = periodo()
st.info("⚠️ **Moverse juntas no significa que una cause a la otra.** Solo dice que, en los meses "
        "estudiados, sus subidas y bajadas coincidieron. Las relaciones que se muestran se "
        "basan en un conjunto de datos ("
        + (f"los meses de {anios.replace('-', ' a ')}" if anios else "los meses estudiados")
        + "); si quieres conocer a fondo la razón de una relación, te invitamos a investigar "
        "más. Y el pasado no garantiza el futuro.")

# El detalle técnico (Pearson, Spearman y los cortes de las frases) se pasó a la sección 7
# el 24/11/2026: aquí solo van palabras sencillas, como pide la rúbrica.
st.caption("¿Quieres saber cómo se calcularon los números de los cuadros? Está en la sección "
           "**ℹ️ ¿Cómo se hizo?**")
