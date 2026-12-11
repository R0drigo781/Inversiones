"""
Sección 6. Busca una inversión: la ficha de cualquiera de las inversiones.

Partes de la página:
  1. Buscador (se puede escribir el nombre). Al abrir muestra Grupo Bimbo.
  2. Ficha: semáforo, tipo, país, sector, años de datos y 8 tarjetas con sus
     medidas (de metricas_inversiones) y su lugar en los 3 tops.
  3. Gráfica de cada año contra CETES 28. Las barras son azules si ese año le
     ganó a CETES y rojas si no. Se sombrean los años de crisis.
  4. Tabla desplegable con el cálculo de cada año: rendimiento en su moneda
     -> en pesos -> sin inflación. Si la inversión está en pesos (MXN), se oculta
     la columna del cambio de moneda, porque siempre sería 0 %.

Importante: se compara REAL contra REAL. La columna cetes_28_pct de
rendimientos_anuales es la tasa nominal (8.08 % en 2008); CETES ya sin
inflación se toma de su propia fila (clave cetes_28: 1.45 % en 2008).

Las filas de cada año se piden a Atlas solo para la inversión elegida
(datos.filas_de), así la página responde en menos de un segundo.
"""
import plotly.graph_objects as go
import streamlit as st

from datos import filas_de, tabla
from estilo import (AZUL, GRIS_CETES, TITULOS_TOP, dinero, estilo_grafica, explicar_columnas,
                    nombre_mes, tipo_sencillo)

POR_DEFECTO = "BIMBOA.MX"   # Grupo Bimbo: empresa mexicana conocida, con los 25 años
REFERENCIA = "cetes_28"
ROJO = "#e34948"
POCA_HISTORIA = 10          # años (igual que ANIOS_CONFIANZA del análisis)
# Años de crisis que se sombrean (los mismos de anios_de_crisis.csv)
CRISIS = {2008: "Crisis financiera", 2020: "Pandemia", 2022: "Inflación mundial"}
COLOR_CRISIS = "#8a8f98"   # gris de las franjas (y de su cuadrito en la leyenda)
OPACIDAD_CRISIS = 0.12
# Qué significa cada columna de la tabla año por año, en palabras sencillas.
COLUMNAS_ANUALES = {
    "Año": "El año que se mide: de diciembre del año anterior a diciembre de ese año.",
    "En su moneda": "Cuánto subió o bajó su valor en su moneda de origen (por ejemplo, Apple en "
                    "dólares y Bimbo en pesos).",
    "Cambio de su moneda vs. peso": "Cuánto subió o bajó esa moneda frente al peso. Si sube, al "
                                    "mexicano le conviene.",
    "En pesos": "Lo que ganó o perdió un mexicano que invirtió con pesos.",
    "Inflación en México": "Cuánto subieron los precios en México ese año.",
    "Sin inflación": "La ganancia de verdad: cuánto más (o menos) podías comprar con tu dinero. "
                     "Son las barras de la gráfica.",
    "CETES 28 sin inflación": "Lo que ganó ese año la inversión más segura de México, también sin "
                              "inflación. Es la línea gris de la gráfica.",
    "¿Le ganó a CETES?": "✅ si ese año ganó más que CETES; ❌ si ganó menos.",
}
# (clave del top, colección de Atlas). El título sale de estilo.TITULOS_TOP.
TOPS = [("top1", "top1_ganancia_riesgo"), ("top2", "top2_seguridad"),
        ("top3", "top3_empresas")]


def etiqueta(fila):
    """Texto de cada opción del buscador: 'Grupo Bimbo · Empresa · México'."""
    partes = [fila["inversion"], tipo_sencillo(fila["categoria"]), fila["pais"]]
    return " · ".join(p for p in partes if isinstance(p, str) and p)


def pct(valor, signo=True):
    """Porcentaje con 2 decimales: "+6.18 %" con signo o "6.18 %" sin él."""
    valor = round(valor, 2) + 0.0  # + 0.0 evita que se vea "-0.00"
    return f"{valor:+.2f} %" if signo else f"{valor:.2f} %"


metricas = tabla("metricas_inversiones").set_index("clave")
opciones = sorted(metricas.index, key=lambda c: metricas.loc[c, "inversion"].lower())
textos = {c: etiqueta(metricas.loc[c]) for c in opciones}

st.title("🔎 Busca una inversión")
st.markdown(f"Elige cualquiera de las **{len(metricas):,} inversiones** para ver su ficha y cómo le fue "
            "**cada año** comparada con CETES 28. Todo está en pesos y ya sin inflación.")
clave = st.selectbox("Escribe o elige una inversión", opciones, format_func=textos.get,
                     index=opciones.index(POR_DEFECTO) if POR_DEFECTO in opciones else 0,
                     key="buscar_inversion")
m = metricas.loc[clave]
es_referencia = clave == REFERENCIA  # CETES 28 no se compara contra sí mismo

# --- Encabezado de la ficha -------------------------------------------
st.header(m["inversion"])
datos_generales = [tipo_sencillo(m["categoria"]), m["pais"], m["sector"], m["indice"],
                   f"moneda {m['moneda']}" if isinstance(m["moneda"], str) else None]
anios = int(m["anios_historia"])
periodo = f"{anios} años de datos ({int(m['primer_anio'])}-{int(m['ultimo_anio'])})"
if m["tiene_huecos"] is True or str(m["tiene_huecos"]).lower() == "true":
    periodo += ", faltan algunos años que no se pudieron calcular"
st.caption(" · ".join(p for p in datos_generales if isinstance(p, str) and p) + " · " + periodo)

semaforo = f"{m['zona_icono']} **{m['zona_nombre']}**: {m['zona_mensaje']}"
caja = {"La mejor zona": st.success, "Gana, pero asusta": st.warning,
        "No convino": st.error}.get(m["zona_nombre"], st.info)  # ⚫ va en azul claro
caja(semaforo)
if anios < POCA_HISTORIA:
    st.warning(f"⚠️ **Poca historia:** solo tiene {anios} años de datos (menos de "
               f"{POCA_HISTORIA}), así que su resultado es menos confiable.")
# El aviso del sesgo de supervivencia se quitó de la ficha el 24/11/2026 (a
# alguien sin conocimientos técnicos no le interesa); se explica en la sección 7.

# --- Tarjetas ---------------------------------------------------------
ayuda_perdida = ("Qué tan fuerte cae en sus meses malos: solo cuentan los meses con pérdida. "
                 f"Es el que ordena el {TITULOS_TOP['top1']} y decide el semáforo.")
if anios < POCA_HISTORIA:
    ayuda_perdida += (f" Como tiene pocos años, para ordenar se usó "
                      f"{pct(m['riesgo_perdida_usado_pct'], signo=False)}, un valor más cercano "
                      "al típico.")
fila1 = st.columns(5)
fila1[0].metric("Ganancia al año", pct(m["ganancia_anual_real_pct"], signo=False), border=True,
                help="Lo que creció en promedio cada año, ya sin inflación (con interés compuesto).")
fila1[1].metric("Riesgo de pérdida", pct(m["riesgo_perdida_pct"], signo=False), border=True,
                help=ayuda_perdida)
fila1[2].metric("Volatilidad (sube y baja)", pct(m["volatilidad_pct"], signo=False), border=True,
                help="Qué tanto cambia su rendimiento de un mes a otro, hacia arriba o hacia "
                     "abajo, llevado a un año. Los meses muy buenos también la suben.")
# Sin "puntos" y sin cortarse (27/11/2026): "al año" va en el título,
# porque "+6.18 % al año" no cabía en la tarjeta.
fila1[3].metric("Contra CETES (al año)",
                "Es la referencia" if es_referencia else pct(m["ventaja_vs_cetes_pct"]),
                border=True,
                help="Cuánto % al año ganó de más (o de menos) que CETES 28 en los mismos años. "
                     "Por ejemplo, si ganó 9 % al año y CETES 2 %, son 7 % más.")
fila1[4].metric("$10,000 se volvieron", dinero(m["valor_final_10000"]), border=True,
                help=f"Si hubieras puesto $10,000 en {int(m['primer_anio']) - 1}, ya descontando la inflación.")
# 26/11/2026 (análisis mensual): meses con pérdida y peor mes; se quitó
# "Mejor año", que ya se ve en la gráfica año por año.
fila2 = st.columns(5)
fila2[0].metric("Meses con pérdida", pct(m["pct_meses_con_perdida"], signo=False), border=True,
                help=f"En cuántos de sus {int(m['meses_historia'])} meses perdió dinero.")
fila2[1].metric(f"Peor mes ({nombre_mes(m['peor_mes'])})", pct(m["peor_mes_pct"]), border=True,
                help="Lo más que perdió en un solo mes.")
fila2[2].metric(f"Peor año ({int(m['peor_anio'])})", pct(m["peor_anio_pct"]), border=True,
                help="Lo más que perdió en un año completo (de diciembre a diciembre).")
fila2[3].metric("Caída máxima", pct(m["caida_maxima_pct"]), border=True,
                help="Lo más que llegó a perder desde su punto más alto antes de recuperarse, "
                     "medido mes a mes.")
# "Años" en el título: "15 de 25 años" se cortaba (27/11/2026).
fila2[4].metric("Años que le ganó a CETES", "Es la referencia" if es_referencia
                else f"{int(m['anios_gano_a_cetes'])} de {anios}", border=True,
                help=f"En cuántos de sus {anios} años ganó más que CETES 28, ya sin inflación.")

# --- Lugar en los tops ------------------------------------------------
# Un renglón por top, con su título completo. Solo texto, sin vínculo
# (24/11/2026): el top abre con 10 lugares, así que un lugar como el 301 no se vería.
lugares = []
for clave_top, coleccion in TOPS:
    top = tabla(coleccion)
    encontrado = top.loc[top["clave"] == clave, "lugar"]
    lugar = ("solo incluye empresas" if encontrado.empty
             else f"lugar {int(encontrado.iloc[0])} de {len(top)}")
    lugares.append(f"**{TITULOS_TOP[clave_top]}:** {lugar}")
st.markdown("**🏆 Lugar en los tops**\n" + "\n".join(f"- {texto}" for texto in lugares))

# --- Datos de cada año ------------------------------------------------
anual = filas_de("rendimientos_anuales", clave)
cetes = filas_de("rendimientos_anuales", REFERENCIA).set_index("anio")["rendimiento_real_pct"]
if anual.empty:
    st.info("No se encontraron los datos año por año de esta inversión.")
    st.stop()
anual["anio"] = anual["anio"].astype(int)
anual["cetes_real"] = anual["anio"].map(cetes)
anual["gano"] = anual["rendimiento_real_pct"] > anual["cetes_real"]

# --- Gráfica ----------------------------------------------------------
st.subheader("📊 ¿Cómo le fue cada año contra CETES?")
fig = go.Figure()
if es_referencia:
    fig.add_trace(go.Bar(x=anual["anio"], y=anual["rendimiento_real_pct"], marker_color=GRIS_CETES,
                         name=m["inversion"], hovertemplate="%{y:+.2f} %"))
else:
    for gano, color, texto in [(True, AZUL, "le ganó a CETES"), (False, ROJO, "no le ganó a CETES")]:
        parte = anual[anual["gano"] == gano]
        if not parte.empty:
            fig.add_trace(go.Bar(x=parte["anio"], y=parte["rendimiento_real_pct"],
                                 marker_color=color, name=f"{m['inversion']}: {texto}",
                                 hovertemplate="%{y:+.2f} %"))
    fig.add_trace(go.Scatter(x=anual["anio"], y=anual["cetes_real"], name="CETES 28",
                             mode="lines+markers", marker=dict(size=5),
                             line=dict(color=GRIS_CETES, width=2, dash="dash"),
                             hovertemplate="%{y:+.2f} %"))
crisis_visibles = [anio for anio in CRISIS if anual["anio"].min() <= anio <= anual["anio"].max()]
for anio in crisis_visibles:
    fig.add_vrect(x0=anio - 0.5, x1=anio + 0.5, fillcolor=COLOR_CRISIS, opacity=OPACIDAD_CRISIS,
                  line_width=0, annotation_text=CRISIS[anio], annotation_position="top",
                  annotation_font_size=11)
if crisis_visibles:
    # Las franjas no salen solas en la leyenda: un cuadrito gris sin datos las explica
    # (27/11/2026). Es un punto vacío para no mover las barras.
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name="Años de crisis",
                             marker=dict(symbol="square", size=13, color=COLOR_CRISIS,
                                         opacity=0.35),
                             hoverinfo="skip"))
fig.update_layout(hovermode="x unified", bargap=0.25)
fig.update_xaxes(title_text="Año", dtick=1 if len(anual) <= 12 else 2)
fig.update_yaxes(title_text="Rendimiento del año, ya sin inflación (%)", ticksuffix=" %",
                 zeroline=True, zerolinecolor="#999999")
st.plotly_chart(estilo_grafica(fig, alto=480), width="stretch")
st.caption("Arriba de cero ganó, abajo perdió. Las franjas grises marcan años de crisis. " + (
    "CETES 28 es la referencia con la que se comparan todas las demás." if es_referencia
    else "Las barras azules le ganaron a CETES ese año; las rojas no."))

# --- Tabla año por año ------------------------------------------------
with st.expander("🧮 Ver la tabla año por año (cómo se calculó cada año)"):
    # Las fórmulas se quitaron el 24/11/2026: aquí solo va lenguaje normal.
    # El recuadro "Qué significa cada columna" ya explica cada paso; las fórmulas están en la
    # sección 7.
    columnas = {"anio": "Año", "rendimiento_original_pct": "En su moneda",
                "variacion_moneda_pct": "Cambio de su moneda vs. peso",
                "rendimiento_pesos_pct": "En pesos", "inflacion_pct": "Inflación en México",
                "rendimiento_real_pct": "Sin inflación", "cetes_real": "CETES 28 sin inflación"}
    en_pesos = m["moneda"] == "MXN"
    if en_pesos:  # en pesos no hay cambio de moneda: la columna siempre diría 0 %
        del columnas["variacion_moneda_pct"]
        st.caption("Como esta inversión está en pesos, no hay cambio de moneda: "
                   "«En su moneda» y «En pesos» son iguales.")
    vista = anual[list(columnas)].rename(columns=columnas)
    if not es_referencia:
        vista["¿Le ganó a CETES?"] = anual["gano"].map({True: "✅ Sí", False: "❌ No"})
    formato = {nombre: st.column_config.NumberColumn(nombre, format="%.2f %%")
               for col, nombre in columnas.items() if col != "anio"}
    formato["Año"] = st.column_config.NumberColumn("Año", format="%d")
    explicar_columnas([(nombre, COLUMNAS_ANUALES[nombre]) for nombre in vista.columns])
    st.dataframe(vista, column_config=formato, hide_index=True, width="stretch")
