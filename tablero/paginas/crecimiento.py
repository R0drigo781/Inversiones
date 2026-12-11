"""
Sección 4. ¿Cuánto valdrían $10,000?

La persona elige hasta 7 inversiones y un año de inicio. Cada línea muestra en
qué se habrían convertido $10,000 invertidos ese año, ya descontando la
inflación. CETES 28 siempre aparece, gris y punteada, como la opción "sin
arriesgar".

Cómo se reinicia en el año elegido: la colección crecimiento_10000 ya trae el
valor de $10,000 desde el primer año de cada inversión. Para empezar en otro
año se divide entre el valor de ese año:
    valor nuevo = valor del año / valor del año inicial x 10,000
Ejemplo: si el oro valía $20,000 en 2005 y $100,036 en 2025, desde 2005 da
100,036 / 20,000 x 10,000 = $50,018.
Las inversiones que no tienen dato en el año elegido no se dibujan y se avisa
desde qué año se pueden ver.
"""
import plotly.graph_objects as go
import streamlit as st

from datos import tabla
from estilo import CATEGORICOS, GRIS_CETES, dinero, estilo_grafica

MONTO = 10_000
REFERENCIA = "cetes_28"
MAXIMO = 7  # inversiones elegidas (más CETES = 8 colores de la paleta)
# Elegidas al abrir la página: oro y las dos bolsas (las bolsas desde 2000; el oro, desde 2004)
POR_DEFECTO = ["oro", "bolsa_mexico", "sp500"]

crecimiento = tabla("crecimiento_10000")
metricas = tabla("metricas_inversiones").set_index("clave")
nombres = metricas["inversion"].to_dict()
primer_anio = crecimiento.groupby("clave")["anio"].min()
ultimo_anio = int(crecimiento["anio"].max())

st.title("💰 ¿Cuánto valdrían hoy $10,000?")
st.markdown(f"Imagina que en un año pusiste **{dinero(MONTO)}** en una inversión y no la tocaste. "
            f"La gráfica muestra cuánto tendrías cada año hasta {ultimo_anio}, **ya descontando la "
            "inflación**. **CETES 28** siempre aparece en gris para comparar: es lo que "
            "habrías tenido sin arriesgar.")

# --- Controles --------------------------------------------------------
opciones = sorted((c for c in nombres if c != REFERENCIA), key=lambda c: nombres[c].lower())
col_sel, col_anio = st.columns([3, 2])
elegidas = col_sel.multiselect(
    f"Elige hasta {MAXIMO} inversiones (puedes escribir para buscar)", opciones,
    default=[c for c in POR_DEFECTO if c in nombres], format_func=nombres.get,
    max_selections=MAXIMO, placeholder="Ejemplo: Bimbo, Bitcoin, Walmart")
# Abre desde el primer año en que existen las inversiones de inicio (26/11/2026: el oro
# empieza en 2004, porque el fondo GLD existe desde noviembre de 2004), así se ven todas.
primeros = crecimiento[crecimiento["clave"].isin(POR_DEFECTO)].groupby("clave")["anio"].min()
anio_inicial = int(primeros.max()) if len(primeros) else int(crecimiento["anio"].min())
anio = col_anio.slider("Desde el año", int(crecimiento["anio"].min()), ultimo_anio - 1,
                       anio_inicial)
# En su propio renglón: en una columna angosta el texto salía cortado ("Escala para gra...").
logaritmica = st.toggle("Escala para grandes diferencias", value=False,
                             help="Útil cuando una inversión creció muchísimo (por ejemplo, "
                                  "Bitcoin) y aplasta a las demás. Cada raya del eje vale "
                                  "el doble (o 2.5 veces) que la anterior, no lo mismo.")


def marcas_eje(minimo, maximo):
    """Marcas legibles para la escala grande: 1, 2 y 5 de cada potencia de 10.

    Sin esto Plotly etiqueta cada número (6,000, 7,000, 8,000...) y se amontonan.
    Devuelve (valores, textos), por ejemplo 20000 -> "$20 mil", 1000000 -> "$1 millón".
    """
    valores, textos = [], []
    potencia = 1
    while potencia <= maximo * 10:
        for base in (1, 2, 5):
            valor = base * potencia
            if minimo / 2 <= valor <= maximo * 2:
                valores.append(valor)
                if valor >= 1_000_000:
                    millones = valor // 1_000_000
                    textos.append(f"${millones:,} millón" if millones == 1
                                  else f"${millones:,} millones")
                elif valor >= 1_000:
                    textos.append(f"${valor // 1_000:,} mil")
                else:
                    textos.append(f"${valor:,}")
        potencia *= 10
    return valores, textos


def serie_desde(clave):
    """Valores de una inversión reiniciados a $10,000 en el año elegido (None si no hay dato)."""
    datos = crecimiento[crecimiento["clave"] == clave].set_index("anio")["valor_real"]
    if anio not in datos.index:
        return None
    return datos.loc[anio:] / datos.loc[anio] * MONTO


# --- Series -----------------------------------------------------------
cetes = serie_desde(REFERENCIA)
series, sin_datos = {}, []
for clave in elegidas:
    serie = serie_desde(clave)
    if serie is None:
        sin_datos.append(clave)
    else:
        series[clave] = serie

if sin_datos:
    st.warning("No se dibujan porque no tienen datos desde " + str(anio) + ": " + "; ".join(
        f"**{nombres[c]}** (se puede ver eligiendo {int(primer_anio[c])} o después)"
        for c in sin_datos))

# --- Frase principal --------------------------------------------------
final_cetes = cetes.iloc[-1]
if series:
    mejor = max(series, key=lambda c: series[c].iloc[-1])
    final_mejor = series[mejor].iloc[-1]
    frase = (f"Si en {anio} hubieras puesto {dinero(MONTO)} en **{nombres[mejor]}**, en "
             f"{ultimo_anio} tendrías **{dinero(final_mejor)}** "
             f"({final_mejor / MONTO:.1f} veces lo que pusiste). "
             f"En CETES 28 tendrías **{dinero(final_cetes)}**.")
    # "\$": con varios "$" en un texto, Streamlit podría leer lo de en medio como fórmula
    st.success(frase.replace("$", r"\$"))
# El aviso del sesgo de supervivencia al elegir empresas se quitó el 24/11/2026 (a
# alguien sin conocimientos técnicos no le interesa); se explica en la sección 7.

# --- Gráfica ----------------------------------------------------------
fig = go.Figure()
for i, (clave, serie) in enumerate(series.items()):
    fig.add_trace(go.Scatter(x=serie.index, y=serie.values, name=nombres[clave], mode="lines",
                             line=dict(color=CATEGORICOS[i], width=2.5),
                             hovertemplate="$%{y:,.0f}"))
fig.add_trace(go.Scatter(x=cetes.index, y=cetes.values, name="CETES 28 (sin arriesgar)",
                         mode="lines", line=dict(color=GRIS_CETES, width=3, dash="dash"),
                         hovertemplate="$%{y:,.0f}"))
fig.add_hline(y=MONTO, line=dict(color="#bbbbbb", width=1, dash="dot"),
              annotation_text="Lo que pusiste", annotation_position="bottom right")
fig.update_layout(hovermode="x unified")
fig.update_xaxes(title_text="Año", dtick=2 if ultimo_anio - anio > 12 else 1)
if logaritmica:
    todos_y = [valor for serie in series.values() for valor in serie.values] + list(cetes.values)
    valores, textos = marcas_eje(min(todos_y), max(todos_y))
    fig.update_yaxes(title_text="Valor (ya sin inflación)", type="log", tickvals=valores,
                     ticktext=textos, minor=dict(showgrid=False))
else:
    fig.update_yaxes(title_text="Valor (ya sin inflación)", tickprefix="$", tickformat=",.0f")
st.plotly_chart(estilo_grafica(fig, alto=520), width="stretch")
st.caption("Pasa el mouse sobre la gráfica para ver el valor de todas las líneas en ese año. "
           "Haz clic en un nombre de la leyenda para ocultar o mostrar su línea.")
if logaritmica:
    st.caption("📏 **Escala para grandes diferencias:** las marcas del eje no van de 10 en 10 "
               "mil, sino que cada una vale el doble (o 2.5 veces) que la de abajo. Así caben en "
               "la misma gráfica una inversión que se multiplicó por 100 y otra que apenas "
               "creció.")

# --- Tarjetas ---------------------------------------------------------
st.subheader(f"💵 En {ultimo_anio} tendrías...")
tarjetas = [(nombres[clave], serie.iloc[-1], metricas.loc[clave, "zona_icono"])
            for clave, serie in series.items()]
tarjetas.append(("CETES 28 (sin arriesgar)", final_cetes, ""))
for inicio in range(0, len(tarjetas), 4):
    for col, (nombre, final, icono) in zip(st.columns(4), tarjetas[inicio:inicio + 4]):
        diferencia = final - final_cetes
        signo = "+" if diferencia >= 0 else "-"  # Streamlit pinta rojo si empieza con "-"
        es_cetes = not icono
        # CETES lleva "Es la referencia" en gris y sin flecha (27/11/2026): así las 4 tarjetas
        # tienen la misma forma y sus números quedan alineados (ver estilo.ESTILO_TARJETAS).
        col.metric(f"{icono} {nombre}".strip(), dinero(final),
                   delta="Es la referencia" if es_cetes
                   else f"{signo}{dinero(abs(diferencia))} contra CETES",
                   delta_color="off" if es_cetes else "normal",
                   delta_arrow="off" if es_cetes else "auto",
                   border=True,
                   help=f"Tu dinero se multiplicó {final / MONTO:.1f} veces desde {anio}.")
st.caption("La flecha compara contra lo que habrías tenido en CETES 28 en los mismos años. "
           "El círculo de color es el semáforo de la inversión con toda su historia "
           "(🟢 la mejor zona, 🟡 gana pero asusta, 🔴 no convino, ⚫ segura pero lenta).")
