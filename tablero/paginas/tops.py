"""
Sección 3. Los 3 tops, cada uno en su pestaña.

  Top 1: mayor ganancia con menor riesgo de pérdida (todas las inversiones).
  Top 2: las más seguras (todas las inversiones).
  Top 3: las empresas que más ganaron.

Cada pestaña tiene su explicación (de conclusiones.json), filtros (elegir por
nombre de una lista en la que se puede escribir, tipo, país, sector y cuántos
lugares mostrar), una gráfica de barras pintada con el color del semáforo (a lo
más MAXIMO_BARRAS barras; si hay más, una nota dice que el resto está en la tabla)
y la tabla. Los filtros no cambian el lugar: si filtras "México", el lugar sigue
siendo el que tiene entre todas.

Vínculos: las otras páginas abren esta con ?top=top1 (o top2, top3) usando
estilo.enlace_top(), y aquí se abre directamente esa pestaña.
"""
import plotly.express as px
import streamlit as st

from datos import conclusiones, tabla
from estilo import (COLOR_ZONA, TITULOS_TOP, ZONAS, estilo_grafica, explicar_columnas,
                    tipo_sencillo)

LUGARES = [10, 25, 50, 100]
MAXIMO_BARRAS = 25   # más barras ya no se leen; el resto se ve en la tabla
TODOS = "Todos"
FIN = [("anios_historia", "Años de historia", "entero"), ("aviso", "Aviso", "texto"),
       ("semaforo", "Semáforo", "texto")]
TOPS = {
    "top1": {"coleccion": "top1_ganancia_riesgo", "pestana": TITULOS_TOP["top1"],
             # Sin "punto" (27/11/2026): el orden se llama como el top.
             "orden": ("ganancia_por_riesgo", "Relación entre ganancia y riesgo"),
             "filtro_tipo": True,
             "columnas": [("lugar", "Lugar", "entero"), ("inversion", "Inversión", "texto"),
                          ("tipo", "Tipo", "texto"),
                          ("ganancia_por_riesgo", "Relación entre ganancia y riesgo", "num"),
                          ("ganancia_anual_real_pct", "Ganancia al año", "pct"),
                          ("riesgo_perdida_pct", "Riesgo de pérdida", "pct"),
                          ("volatilidad_pct", "Volatilidad (sube y baja)", "pct"),
                          ("ventaja_vs_cetes_pct", "Ganó de más que CETES (% al año)", "pct"),
                          ("valor_final_10000", "$10,000 se volvieron", "dinero"), *FIN]},
    "top2": {"coleccion": "top2_seguridad", "pestana": TITULOS_TOP["top2"],
             "orden": ("puntaje_final", "Puntaje de seguridad (0 a 100)"), "filtro_tipo": True,
             "columnas": [("lugar", "Lugar", "entero"), ("inversion", "Inversión", "texto"),
                          ("tipo", "Tipo", "texto"),
                          ("puntaje_final", "Puntaje de seguridad", "num"),
                          ("volatilidad_pct", "Volatilidad (sube y baja)", "pct"),
                          ("pct_meses_con_perdida", "Meses con pérdida", "pct"),
                          ("peor_mes_pct", "Peor mes", "pct"),
                          ("caida_maxima_pct", "Caída máxima", "pct"),
                          ("ganancia_anual_real_pct", "Ganancia al año", "pct"), *FIN]},
    "top3": {"coleccion": "top3_empresas", "pestana": TITULOS_TOP["top3"],
             "orden": ("ganancia_anual_real_pct", "Ganancia al año, sin inflación (%)"),
             "filtro_tipo": False,
             "columnas": [("lugar", "Lugar", "entero"), ("inversion", "Empresa", "texto"),
                          ("pais", "País", "texto"), ("sector", "Sector", "texto"),
                          ("ganancia_anual_real_pct", "Ganancia al año", "pct"),
                          ("volatilidad_pct", "Volatilidad (sube y baja)", "pct"),
                          ("valor_final_10000", "$10,000 se volvieron", "dinero"), *FIN]},
}
FORMATOS = {"pct": "%.2f %%", "num": "%.2f", "dinero": "$%,.0f", "entero": "%d"}
# Anchos fijos (en píxeles) para columnas que Streamlit encoge cuando la tabla trae
# muchas columnas (pasaba con "Aviso" en el Top 1).
ANCHOS = {"aviso": 200}
# Qué significa cada columna, en palabras sencillas (se muestra arriba de la tabla).
DESCRIPCIONES = {
    "lugar": "Su posición en este top (1 = la mejor). Si usas los filtros, conserva el lugar que "
             "tiene entre todas.",
    "inversion": "El nombre de la inversión.",
    "tipo": "Qué clase de inversión es: una empresa, CETES o bonos, una bolsa (índice oficial), "
            "oro, etc.",
    "pais": "El país de la empresa.",
    "sector": "A qué se dedica la empresa (tecnología, salud, finanzas...).",
    "ganancia_por_riesgo": "Lo que ganó de más que CETES al año, dividido entre su riesgo de "
                           "pérdida. Mientras más alto, mejor: ganó mucho y, en sus meses malos, "
                           "perdió poco.",
    "ganancia_anual_real_pct": "Cuánto creció el dinero en promedio cada año, ya sin inflación.",
    # Explicación corta a propósito (24/11/2026): el detalle está en la sección 7.
    "riesgo_perdida_pct": "Qué tan fuerte cae en sus meses malos. Solo cuentan los meses con "
                          "pérdida.",
    "volatilidad_pct": "Qué tanto sube y baja su valor de un mes a otro, hacia arriba o hacia "
                       "abajo, llevado a un año. Los meses muy buenos también la suben.",
    "ventaja_vs_cetes_pct": "Cuánto % al año ganó de más que CETES en los mismos años (por "
                            "ejemplo, si ganó 9 % al año y CETES 2 %, son 7 % más). Si es negativo, ganó "
                            "menos que CETES.",
    "valor_final_10000": "En qué se habrían convertido $10,000 invertidos al inicio, ya "
                         "descontando la inflación.",
    "puntaje_final": "Calificación de 0 a 100 de qué tan segura fue: junta la volatilidad, los meses "
                     "con pérdida, el peor mes y la caída máxima. Baja si tiene pocos años de datos.",
    "pct_meses_con_perdida": "En qué parte de sus meses perdió dinero.",
    "peor_mes_pct": "Lo más que perdió en un solo mes.",
    "caida_maxima_pct": "Lo más que llegó a perder desde su punto más alto, aunque fuera en varios "
                        "meses seguidos.",
    "anios_historia": "Cuántos años de datos tiene. Con menos de 10, el resultado es menos "
                      "confiable.",
    "aviso": "⚠️ *poca historia* = tiene menos de 10 años de datos.",
    "semaforo": "Su color: 🟢 la mejor zona, 🟡 gana pero asusta, 🔴 no convino, ⚫ segura pero "
                "lenta.",
}


def preparar(clave):
    """Lee el top de Atlas y agrega las columnas de texto que se muestran."""
    df = tabla(TOPS[clave]["coleccion"]).sort_values("lugar")
    df["tipo"] = df["categoria"].map(tipo_sencillo)
    df["semaforo"] = df["zona_icono"].fillna("") + " " + df["zona_nombre"].fillna("")
    for col in ("aviso", "pais", "sector"):
        df[col] = df[col].fillna("")
    return df


def filtros(clave, df):
    """Dibuja los filtros de una pestaña y devuelve las filas que cumplen."""
    c1, c2, c3, c4, c5 = st.columns([2, 2, 1.5, 1.5, 1])
    # Lista en la que se puede escribir para buscar, igual que en la sección 4.
    nombres = c1.multiselect("🔎 Buscar por nombre (escribe para buscar)",
                             sorted(df["inversion"].unique(), key=str.lower),
                             key=f"buscar_{clave}", placeholder="Ejemplo: Bimbo, Oro, CETES")
    if TOPS[clave]["filtro_tipo"]:
        tipos = sorted(df["tipo"].unique())
        elegidos = c2.multiselect("Tipo", tipos, default=tipos, key=f"tipo_{clave}",
                                  placeholder="Todos")
        if elegidos:
            df = df[df["tipo"].isin(elegidos)]
    paises = [TODOS] + sorted(p for p in df["pais"].unique() if p)
    pais = c3.selectbox("País", paises, key=f"pais_{clave}")
    sectores = [TODOS] + sorted(s for s in df["sector"].unique() if s)
    sector = c4.selectbox("Sector", sectores, key=f"sector_{clave}")
    lugares = c5.selectbox("Mostrar", LUGARES, key=f"n_{clave}",
                           format_func=lambda n: f"{n} lugares")
    if nombres:
        df = df[df["inversion"].isin(nombres)]
    if pais != TODOS:
        df = df[df["pais"] == pais]
    if sector != TODOS:
        df = df[df["sector"] == sector]
    return df.head(lugares)


def grafica(clave, vista):
    """Barras horizontales del valor con el que se ordena el top (máximo MAXIMO_BARRAS)."""
    col, nombre = TOPS[clave]["orden"]
    barras = vista.head(MAXIMO_BARRAS).iloc[::-1]  # el mejor lugar arriba
    fig = px.bar(barras, x=col, y="inversion", orientation="h", color="zona_nombre",
                 color_discrete_map=COLOR_ZONA, category_orders={"zona_nombre": ZONAS},
                 hover_name="inversion", custom_data=["lugar", "anios_historia"],
                 labels={col: nombre, "inversion": "", "zona_nombre": ""})
    fig.update_traces(hovertemplate=(f"<b>%{{hovertext}}</b><br>Lugar %{{customdata[0]}}<br>"
                                     f"{nombre}: %{{x:.2f}}<br>"
                                     "Años de historia: %{customdata[1]}<extra></extra>"))
    fig.update_yaxes(categoryorder="array", categoryarray=list(barras["inversion"]))
    return estilo_grafica(fig, alto=max(320, 30 * len(barras) + 90))


def mostrar(clave, df, info):
    """Una pestaña completa: explicación, filtros, gráfica y tabla."""
    st.subheader(info["titulo"])
    st.caption(info["explicacion"])
    # Top 1 (26/11/2026): qué dice el lugar y qué dice el color (una 🟡 puede estar arriba).
    if info.get("como_leer_color"):
        st.info(info["como_leer_color"])
    vista = filtros(clave, df)
    if vista.empty:
        st.info("Ninguna inversión cumple con esos filtros.")
        return
    st.plotly_chart(grafica(clave, vista), width="stretch", key=f"grafica_{clave}")
    if len(vista) > MAXIMO_BARRAS:
        st.caption(f"📊 La gráfica solo puede mostrar {MAXIMO_BARRAS} inversiones para que se "
                   f"lea bien; las {len(vista) - MAXIMO_BARRAS} restantes de la lista las ves "
                   "en la tabla de abajo.")
    columnas = TOPS[clave]["columnas"]
    if not vista["aviso"].str.strip().any():  # sin avisos, la columna sería un hueco vacío
        columnas = [c for c in columnas if c[0] != "aviso"]
    config = {col: (st.column_config.TextColumn(nombre, width=ANCHOS.get(col)) if tipo == "texto"
                    else st.column_config.NumberColumn(nombre, format=FORMATOS[tipo]))
              for col, nombre, tipo in columnas}
    explicar_columnas([(nombre, "El nombre de la empresa." if nombre == "Empresa"
                        else DESCRIPCIONES[col]) for col, nombre, _ in columnas])
    st.dataframe(vista[[c for c, _, _ in columnas]], column_config=config,
                 hide_index=True, width="stretch")


c = conclusiones()
st.title("🏆 Los 3 tops")
# Desde el 27/11/2026; antes "ganar sin sustos, no perder o ganar lo más posible".
st.markdown("Tres formas de responder la pregunta, según lo que más te importe: **mejor "
            "ganancia con relación al riesgo**, **mantener el dinero seguro** u **obtener la "
            "mayor ganancia**.")
# Si se llegó desde un vínculo (?top=top2), se abre esa pestaña; si no, la primera.
pedido = st.query_params.get("top")
inicial = TOPS[pedido]["pestana"] if pedido in TOPS else None
for pestana, clave in zip(st.tabs([t["pestana"] for t in TOPS.values()], default=inicial),
                          TOPS):
    with pestana:
        mostrar(clave, preparar(clave), c[clave])
