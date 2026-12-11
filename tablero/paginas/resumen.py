"""
Sección 1. Resumen: la respuesta del proyecto en un vistazo.

Muestra la pregunta, cuatro tarjetas con los ganadores (CETES como
referencia, la mejor inversión fija, la mejor bolsa con índice oficial y la mejor
empresa), la respuesta en palabras sencillas, cómo les fue a las inversiones según el
semáforo (con el desplegable "Conceptos clave": la volatilidad y el riesgo de pérdida por
mes, con CETES 28 y el oro; los ejemplos los calcula el análisis y vienen en
conclusiones.json, desde el 26/11/2026) y algunos hallazgos. Desde
el 27/11/2026 no dice "puntos" ni tiene vínculos a los tops. Todo sale de conclusiones.json y de
metricas_inversiones (en Atlas); no hay números escritos a mano.
"""
import streamlit as st

from datos import conclusiones, resumen_limpieza, tabla
from estilo import COLOR_ZONA, ICONO_ZONA, TITULOS_TOP, ZONAS, contra_cetes, dinero, pct

c = conclusiones()
# Años del análisis ("2001-2025"): los escribe la limpieza, no están escritos a mano.
anio_inicio, anio_fin = resumen_limpieza()["periodo"].split("-")
metricas = tabla("metricas_inversiones")
por_nombre = metricas.set_index("inversion")
por_clave = metricas.set_index("clave")
cetes = por_clave.loc["cetes_28"]


def tarjeta(columna, icono, titulo, nombre, linea_1, linea_2):
    """Una tarjeta con borde: título pequeño, nombre grande y dos datos."""
    with columna.container(border=True):
        st.caption(f"{icono} {titulo}")
        st.markdown(f"### {nombre}")
        st.markdown(linea_1)
        st.caption(linea_2.replace("$", r"\$"))  # dos "$" en un texto se leerían como fórmula


st.title(f"📈 {c['pregunta']}")
st.markdown(
    f"Comparamos **{len(metricas):,} inversiones** de México y del mundo entre **{anio_inicio} y {anio_fin}**. "
    "Todo está **en pesos y ya descontando la inflación**, y se compara "
    "contra **CETES a 28 días**, la inversión más segura de México.")

# --- Tarjetas con los ganadores --------------------------------------
fija = c["top1"]["mejor_fija"]
bolsa = c["top1"]["mejor_bolsa"]
empresa = c["top1"]["primeros"][0]
ventaja_fija = por_nombre.loc[fija["inversion"], "ventaja_vs_cetes_pct"]
ventaja_bolsa = por_nombre.loc[bolsa["inversion"], "ventaja_vs_cetes_pct"]

col1, col2, col3, col4 = st.columns(4)
tarjeta(col1, "🏦", "La referencia", "CETES a 28 días",
        f"Ganó **{pct(cetes['ganancia_anual_real_pct'])}** al año",
        f"$10,000 se volvieron {dinero(cetes['valor_final_10000'])}")
# Revisión visual (27/11/2026): sin "puntos"; las 4 tarjetas dicen "Ganó X % al año" y
# las de la inversión fija y la bolsa agregan cuánto más que CETES (en los mismos años).
tarjeta(col2, "🥇", "Mejor inversión fija", fija["inversion"],
        f"Ganó **{pct(fija['ganancia_anual_real_pct'])}** al año: "
        f"**{contra_cetes(ventaja_fija)}**",
        f"$10,000 se volvieron {dinero(fija['valor_final_10000'])}")
tarjeta(col3, "📊", "Mejor bolsa (índice oficial)", bolsa["inversion"],
        f"Ganó **{pct(bolsa['ganancia_anual_real_pct'])}** al año: "
        f"**{contra_cetes(ventaja_bolsa)}**",
        f"$10,000 se volvieron {dinero(bolsa['valor_final_10000'])}")
tarjeta(col4, "🏆", "Mejor empresa (mejor relación ganancia-riesgo)", empresa["inversion"],
        f"Ganó **{pct(empresa['ganancia_anual_real_pct'])}** al año",
        f"$10,000 se volvieron {dinero(empresa['valor_final_10000'])}")

# --- La respuesta en palabras sencillas -------------------------------
st.subheader("📝 La respuesta en pocas palabras")
# r"\$": las frases traen montos como "$10,000 ... $17,813" (dos "$" se leerían como fórmula)
st.markdown("\n".join(f"- {frase}".replace("$", r"\$") for frase in c["respuesta_principal"]))

# El recuadro "👉 Explora los 3 tops" (24/11/2026) se quitó el
# 27/11/2026, junto con el vínculo al Top 1 de "Conceptos clave": los tops están en el menú.
# El sesgo de supervivencia solo se explica en la sección 7 (primera limitación): desde el
# 24/11/2026 no va en la portada, porque confundía, ni en las secciones 2,
# 4 y 6.

# --- Volatilidad y riesgo de pérdida, con ejemplos reales -------------
# Desde el 26/11/2026 (análisis mensual) el riesgo se mide por MES. Los ejemplos los
# calcula el análisis con la tabla mensual y los guarda en conclusiones.json
# ("explicacion_riesgo"), porque la tabla mensual no se sube a Atlas (sale de los precios
# mensuales de Yahoo). Si la base todavía tiene unas conclusiones sin ese bloque, se omiten.
ejemplos = c.get("explicacion_riesgo") or {}
# "Conceptos clave": nombre desde el 27/11/2026 (antes "¿Qué significan la
# volatilidad y el riesgo de pérdida?").
with st.expander("📖 Conceptos clave"):
    st.markdown(
        "Medimos el riesgo de dos formas, **mes a mes**, y lo llevamos a un año para "
        "compararlo con la ganancia:\n\n"
        "**1. Volatilidad: qué tanto sube y baja su valor.** Mientras más grande, más "
        "sorpresas: un mes puede ganar mucho y el siguiente perder. Por ejemplo:")
    st.markdown("\n".join(
        f"- **{v['inversion']}**, volatilidad de **{pct(v['volatilidad_pct'])}** al año: en un "
        f"mes normal ganó entre **{pct(v['bajo_mes_pct'], 2)}** y **{pct(v['alto_mes_pct'], 2)}** "
        f"(así pasó en {v['meses_normales']} de {v['meses']} meses)."
        for v in ejemplos.get("volatilidad", [])))
    # Espacio entre el punto 1 y el punto 2.
    st.write("")
    riesgo = ejemplos.get("riesgo")
    st.markdown(
        "**2. Riesgo de pérdida: qué tan fuerte cae en sus meses malos.** Solo cuentan los "
        "meses en que perdió dinero; subir mucho no lo aumenta."
        + (f" Por ejemplo, el **{riesgo['inversion'].lower()}** perdió en "
           f"{riesgo['meses_con_perdida']} de {riesgo['meses']} meses (su peor mes, "
           f"{riesgo['peor_mes']}: **{pct(riesgo['peor_mes_pct'])}**) y su riesgo de pérdida es "
           f"de **{pct(riesgo['riesgo_perdida_pct'])}** al año." if riesgo else "")
        + f"\n\n**Para el {TITULOS_TOP['top1']} y el semáforo usamos el riesgo de pérdida**, "
        "porque a quien invierte le preocupa perder dinero, no ganar de más.\n\n"
        # 24/11/2026: se aclara para qué sirve la volatilidad.
        "**La volatilidad es un dato de apoyo para tomar decisiones:** si es alta, el valor de "
        "tu inversión puede cambiar mucho de un mes a otro, y eso la hace menos segura.")
    # El recuadro "¿Por qué mes a mes?" (Constellation) se quitó del Resumen el 27/11/2026;
    # ese ejemplo sigue en la sección 7.

# --- Semáforo ---------------------------------------------------------
st.subheader("🚦 ¿Cómo les fue a las inversiones?")
st.caption("A cada inversión le pusimos un color según cuánto le ganó a CETES y qué tanto "
           "cayó en sus meses malos (su riesgo de pérdida).")
conteo = metricas["zona_nombre"].value_counts()
mensajes = metricas.groupby("zona_nombre")["zona_mensaje"].first()
for columna, zona in zip(st.columns(4), ZONAS):
    with columna.container(border=True):
        st.markdown(f"<div style='font-size:2rem;font-weight:700;color:{COLOR_ZONA[zona]}'>"
                    f"{ICONO_ZONA[zona]} {conteo.get(zona, 0):,}</div>", unsafe_allow_html=True)
        st.markdown(f"**{zona}**")
        st.caption(mensajes.get(zona, ""))

with st.expander("¿Cómo se decide el color?"):
    tipico = metricas["riesgo_perdida_pct"].median()
    st.markdown(
        "Se revisan estas preguntas en orden; la primera que se cumple decide el color:\n"
        "1. ⚫ **Segura pero lenta:** su valor casi no sube ni baja (volatilidad de 5 % o menos) "
        "y gana casi lo mismo que CETES.\n"
        "2. 🔴 **No convino:** ganó casi lo mismo que CETES o menos (menos de 1 % al año de "
        "diferencia).\n"
        f"3. 🟢 **La mejor zona:** le ganó a CETES y su riesgo de pérdida es igual o menor que "
        f"el de la inversión típica ({pct(tipico)}).\n"
        "4. 🟡 **Gana, pero asusta:** le ganó a CETES, pero en sus meses malos cayó más que "
        f"la inversión típica (riesgo de pérdida de {pct(tipico)}).")
    # Se quitó el párrafo "Ver arriba… menos de 10 años…" (27/11/2026);
    # la mezcla con el típico se explica en la sección 7.

# --- Hallazgos --------------------------------------------------------
st.subheader("💡 ¿Sabías que...?")
# El hallazgo del semáforo ya se ve en las tarjetas de arriba.
st.markdown("\n".join(f"- {frase}".replace("$", r"\$") for frase in c["hallazgos"]
                      if not frase.startswith("Semáforo")))
