"""
Sección 7. ¿Cómo se hizo? Metodología, calidad de los datos, limitaciones, ética y fuentes.

Bloques, de arriba a abajo:
  1. El camino de los datos: los 6 pasos del proyecto, con números reales (2 renglones
     de 3 cuadros desde el 27/11/2026).
  2. Todo en pesos y sin inflación: Apple en 2024, paso a paso.
  3. Las medidas de cada inversión: qué significa cada medida (con el oro de ejemplo), las
     reglas del semáforo y de los tops, las fórmulas y el detalle técnico de
     los mapas de calor (Pearson y Spearman; se movió aquí desde la sección 5).
     Desde el 27/11/2026, debajo de cada fórmula va qué significa cada símbolo.
  4. Calidad de los datos: qué hizo la limpieza con cada fuente (vacíos,
     duplicados, registros excluidos y por qué). Sale de resumen_limpieza,
     que escribe Transformacion/limpieza/reporte.py con los mismos datos que
     reporte_limpieza.md.
  5. Limitaciones y 6. Consideraciones éticas: de conclusiones.json. La primera
     limitación explica el sesgo de supervivencia con el ejemplo del IPC. (El bloque del
     error de las canastas, ya corregido, se quitó el 27/11/2026.)
  7. Fuentes: de dónde salió cada dato y con qué condiciones se usa.

Los números se leen de los datos al abrir la página. Las reglas del semáforo y
de los tops sí están escritas aquí (RIESGO_SEGURA, MARGEN_CETES y
ANIOS_CONFIANZA) y deben ser iguales a las de Transformacion/analisis/tops.py,
metricas.py y herramientas.py: si esa regla cambia, hay que cambiarla también aquí.
El riesgo de pérdida típico (la mediana) se calcula en vivo con los datos.

Desde el 24/11/2026: el Top 1 y el semáforo usan el riesgo de pérdida; lo que
antes se llamaba "riesgo" ahora se llama volatilidad.
Desde el 26/11/2026 (análisis mensual): la ganancia se mide por año y el riesgo por
mes (× √12), los mapas usan meses, el Top 1 se llama "Mejor relación entre ganancia y
riesgo", FRED es una fuente nueva y Damodaran solo sirve para comprobar.
"""
import streamlit as st

from datos import conclusiones, estado, filas_de, resumen_limpieza, tabla
from estilo import dinero, enlace_top, explicar_columnas, nombre_mes

# Iguales a Transformacion/analisis/tops.py (las dos primeras) y herramientas.py
RIESGO_SEGURA = 5     # % de volatilidad máxima para "Segura pero lenta"
MARGEN_CETES = 1      # puntos al año que debe ganarle a CETES para que valga la pena
ANIOS_CONFIANZA = 10  # con 10 años o más se confía al 100 % (Top 2, "poca historia" y la
#                       mezcla del riesgo de pérdida en el Top 1)
MESES_CONFIANZA = ANIOS_CONFIANZA * 12  # lo mismo en meses (solo hay años completos)
MINIMO_ANIOS_MAPAS = 8  # años en común mínimos para comparar dos inversiones (mapas)
MINIMO_MESES_MAPAS = MINIMO_ANIOS_MAPAS * 12  # 96 meses: los mapas usan meses desde el 26/11

EJEMPLO_CONVERSION = ("AAPL", 2024)  # Apple en 2024: subió en dólares y el dólar también subió
EJEMPLO_MEDIDAS = "oro"
MONEDAS = {"USD": "dólares", "MXN": "pesos", "EUR": "euros", "GBP": "libras", "JPY": "yenes"}
FLECHA = ("<div style='text-align:center;font-size:1.6rem;color:#8a8f98;"
          "margin-top:2.6rem'>➜</div>")
POR_RENGLON = 3   # cuadros por renglón en "El camino de los datos"


def md(texto):
    """Escapa "$" y "*" en textos que vienen de los datos.

    Streamlit leería lo que está entre dos "$" como fórmula y un "*" como cursiva.
    """
    return str(texto).replace("$", r"\$").replace("*", r"\*")


def simbolos(pares):
    """Debajo de una fórmula, qué significa cada símbolo (27/11/2026).

    pares: [(símbolo, qué significa)]. Los símbolos se escriben con letras y subíndices de
    texto (rₘ, Y₀), no con "$...$": dos "$" en un texto se leerían como fórmula.
    """
    st.markdown("\n".join(f"- **{simbolo}**: {significado}" for simbolo, significado in pares))


def miles(valor):
    """260420 -> '260,420'; vacío -> '—'."""
    return "—" if valor is None else f"{valor:,}"


def filas_del_archivo(fuentes, nombre):
    """Filas con que la limpieza guardó un archivo (por ejemplo, rendimientos_anuales.csv)."""
    for fuente in fuentes:
        for archivo in fuente["archivos"]:
            if archivo["nombre"] == nombre:
                return archivo["filas"]
    return None


c = conclusiones()
resumen = resumen_limpieza()
fuentes = resumen["fuentes"]
metricas = tabla("metricas_inversiones").set_index("clave")
info = estado()
filas_leidas = sum(f["filas_leidas"] or 0 for f in fuentes)
filas_tabla = filas_del_archivo(fuentes, "rendimientos_anuales.csv")
filas_mes = filas_del_archivo(fuentes, "rendimientos_mensuales.csv")

st.title("ℹ️ ¿Cómo se hizo?")
st.markdown(f"**La pregunta del proyecto:** {md(c['pregunta'])}")
st.markdown("Aquí se explica de dónde salieron los datos, cómo se limpiaron y cómo se midió cada "
            "inversión, para que cualquiera pueda revisar el trabajo.")

# ======================================================================
# 1. El camino de los datos
# ======================================================================
st.header("🛤️ 1. El camino de los datos")
if info.get("documentos") and info.get("colecciones"):
    atlas = (f"{info['documentos']:,} documentos",
             f"En {info['colecciones']} colecciones de la base {info['base']}, en la nube.")
else:
    atlas = ("sin conexión", "Ahora mismo el tablero usa los archivos locales de respaldo.")
pasos = [
    ("🌐", "Fuentes", "7 sitios", "Banxico, BCE, FRED, OCDE, Wikipedia, Yahoo Finance y "
     "Damodaran (este, solo para comprobar)."),
    ("📥", "Extracción", f"{filas_leidas:,} filas",
     "Se descargan con pausas y se guardan sin modificar."),
    ("🧹", "Limpieza", f"{miles(filas_tabla)} filas",
     "Un rendimiento por año e inversión, en pesos y sin inflación"
     + (f", y {filas_mes:,} por mes." if filas_mes else ".")),
    ("📊", "Análisis", f"{len(metricas):,} inversiones",
     "Ganancia por año; riesgo de pérdida por mes; semáforo, tops y mapas de calor."),
    ("🗄️", "MongoDB Atlas", *atlas),
    ("📈", "Tablero", "lo que estás viendo", "Lee los datos de Atlas y los muestra con gráficas."),
]
# Dos renglones de 3 cuadros (27/11/2026: los 6 en un renglón salían
# muy juntos). Cada cuadro lleva su número para que se lea el orden al pasar de renglón.
for inicio in range(0, len(pasos), POR_RENGLON):
    renglon = pasos[inicio:inicio + POR_RENGLON]
    columnas = st.columns([4, 1] * (POR_RENGLON - 1) + [4])
    for j, (icono, nombre, numero, texto) in enumerate(renglon):
        with columnas[2 * j].container(border=True):
            st.markdown(f"**{icono} {inicio + j + 1}. {nombre}**")
            st.markdown(f"#### {numero}")
            st.caption(texto)
        if j < len(renglon) - 1:
            columnas[2 * j + 1].markdown(FLECHA, unsafe_allow_html=True)

# ======================================================================
# 2. Todo en pesos y sin inflación
# ======================================================================
st.header("💱 2. Todo en pesos y sin inflación")
st.markdown("Para comparar inversiones de distintos países, el rendimiento de cada mes y de cada año se pasó a "
            "**pesos** y luego se le quitó la **inflación de México**. Así todas se miden igual "
            "que CETES. Un ejemplo real:")
clave, anio = EJEMPLO_CONVERSION
fila = filas_de("rendimientos_anuales", clave)
fila = fila[fila["anio"] == anio]
if not fila.empty:
    f = fila.iloc[0]
    nombre = metricas.loc[clave, "inversion"] if clave in metricas.index else clave
    moneda = MONEDAS.get(f["moneda"], f["moneda"])
    # 5 decimales: con 4 (1.3071 × 1.2286) la cuenta a mano daría 60.59 % y no 60.58 %
    a, b = 1 + f["rendimiento_original_pct"] / 100, 1 + f["variacion_moneda_pct"] / 100
    p, i_ = 1 + f["rendimiento_pesos_pct"] / 100, 1 + f["inflacion_pct"] / 100
    paso1, paso2, paso3 = st.columns(3)
    with paso1.container(border=True):
        st.markdown("**1️⃣ En su moneda**")
        st.markdown(f"En {anio}, {nombre} subió **{f['rendimiento_original_pct']:.2f} %** en "
                    f"{moneda}.")
    with paso2.container(border=True):
        st.markdown("**2️⃣ En pesos**")
        st.markdown(f"Ese año, los {moneda} subieron **{f['variacion_moneda_pct']:.2f} %** contra "
                    f"el peso:  \n{a:.5f} × {b:.5f} − 1 = **{f['rendimiento_pesos_pct']:.2f} %**")
    with paso3.container(border=True):
        st.markdown("**3️⃣ Sin inflación**")
        st.markdown(f"La inflación en México fue de **{f['inflacion_pct']:.2f} %**:  \n"
                    f"{p:.5f} ÷ {i_:.5f} − 1 = **{f['rendimiento_real_pct']:.2f} %**")
    st.caption("Si la moneda baja contra el peso, la ganancia en pesos es menor; si la inflación es "
               "alta, la ganancia real es menor. CETES ya está en pesos: solo se le quita la "
               "inflación.")

# ======================================================================
# 3. Las medidas de cada inversión
# ======================================================================
st.header("📏 3. Cómo medimos cada inversión")
o = metricas.loc[EJEMPLO_MEDIDAS]
explicacion = c.get("explicacion_riesgo") or {}
por_meses = explicacion.get("por_meses")
st.info(
    "**La ganancia se mide por año y el riesgo por mes.** Juntar los 12 meses de un año da lo "
    "mismo que el año, así que la ganancia no cambia; pero con cerca de 300 meses en lugar de 25 "
    "años se ven las caídas que pasan dentro del año."
    + (f" Por ejemplo, {por_meses['inversion']} nunca cerró un año perdiendo, pero perdió en "
       f"{por_meses['meses_con_perdida']} de sus {por_meses['meses']} meses y llegó a caer "
       f"{abs(por_meses['caida_maxima_pct']):.1f} %." if por_meses else ""))
st.markdown(f"Cada inversión se resume con estas medidas. Como ejemplo, el "
            f"**{o['inversion'].lower()}** ({int(o['anios_historia'])} años, "
            f"{int(o['meses_historia'])} meses):")
glosario = [
    ("Ganancia al año", "Cuánto creció el dinero en promedio cada año, ya sin inflación y con "
     "interés compuesto.", f"{o['ganancia_anual_real_pct']:.2f} %"),
    ("Riesgo de pérdida", "Qué tan fuerte cae en sus meses malos, llevado a un año. Solo "
     "cuentan los meses con pérdida: subir mucho no lo aumenta. Ordena el Top 1 y decide el "
     "semáforo.",
     f"{o['riesgo_perdida_pct']:.2f} %"),
    ("Volatilidad (sube y baja)", "Qué tanto cambia su rendimiento de un mes a otro, hacia arriba "
     "o hacia abajo, llevado a un año. Los meses muy buenos también la suben.",
     f"{o['volatilidad_pct']:.2f} %"),
    # Sin "puntos" en el nombre (27/11/2026); aquí se aclara que en
    # finanzas a esta diferencia se le llama así.
    ("Contra CETES", "Cuánto % al año ganó de más (o de menos) que CETES 28 en los mismos "
     f"años. Ejemplo: {o['ganancia_anual_real_pct']:.1f} % contra "
     f"{o['cetes_anual_real_pct']:.1f} % de CETES = {o['ventaja_vs_cetes_pct']:+.1f} % al año. "
     "En finanzas, a esta diferencia se le llama «puntos».",
     f"{o['ventaja_vs_cetes_pct']:+.2f} % al año"),
    ("Relación entre ganancia y riesgo", "Lo que ganó de más que CETES al año, dividido entre "
     "su riesgo de pérdida. Ordena el Top 1.", f"{o['ganancia_por_riesgo']:.2f}"),
    ("Meses con pérdida", "En qué parte de sus meses perdió dinero.",
     f"{o['pct_meses_con_perdida']:.0f} % de los meses"),
    ("Peor mes", "Lo más que perdió en un solo mes.",
     f"{o['peor_mes_pct']:+.2f} % ({nombre_mes(o['peor_mes'])})"),
    ("Caída máxima", "Lo más que llegó a perder desde su punto más alto, aunque fuera en varios "
     "meses seguidos.", f"{o['caida_maxima_pct']:+.2f} %"),
    ("Puntaje de seguridad", "De 0 a 100: junta la volatilidad, los meses con pérdida, el peor mes y "
     "la caída máxima. Ordena el Top 2.", f"{o['puntaje_final']:.1f}"),
    ("$10,000 se volvieron", "En qué se habrían convertido $10,000, ya descontando la inflación.",
     dinero(o["valor_final_10000"])),
]
st.markdown("| Medida | Qué significa | Ejemplo: " + md(o["inversion"]) + " |\n|---|---|---:|\n"
            + "\n".join(f"| **{md(m)}** | {md(q)} | {md(e)} |" for m, q, e in glosario))

tipico = metricas["riesgo_perdida_pct"].median()
cuantas = metricas["zona_nombre"].value_counts()
col_semaforo, col_tops = st.columns(2)
with col_semaforo:
    st.markdown("##### 🚦 El semáforo (se revisa en este orden)")
    st.markdown(
        f"- ⚫ **Segura pero lenta:** su volatilidad es de {RIESGO_SEGURA} % o menos y le ganó a "
        f"CETES por menos de {MARGEN_CETES} % al año ({cuantas.get('Segura pero lenta', 0):,} "
        "inversiones).\n"
        f"- 🔴 **No convino:** le ganó a CETES por menos de {MARGEN_CETES} % al año, o perdió "
        f"contra CETES ({cuantas.get('No convino', 0):,}).\n"
        f"- 🟢 **La mejor zona:** le ganó a CETES por {MARGEN_CETES} % al año o más, con un "
        f"riesgo de pérdida de {tipico:.2f} % o menos, el de la inversión típica (la mediana) "
        f"({cuantas.get('La mejor zona', 0):,}).\n"
        f"- 🟡 **Gana, pero asusta:** le ganó a CETES por {MARGEN_CETES} % al año o más, pero con un "
        f"riesgo de pérdida mayor a {tipico:.2f} % ({cuantas.get('Gana, pero asusta', 0):,}).\n\n"
        f"Con menos de {ANIOS_CONFIANZA} años se usa el riesgo de pérdida mezclado con el típico "
        "(ver las fórmulas).")
with col_tops:
    st.markdown("##### 🏆 Los tres tops")
    st.caption("Da clic en el nombre de cada top para ir a él.")
    # Cada título es un vínculo a su pestaña de la sección 3 (24/11/2026).
    explicacion_tops = {
        "top1": "Todas las inversiones, ordenadas por la relación entre ganancia y riesgo (lo "
                "que ganó de más que CETES ÷ su riesgo de pérdida): la mejor relación entre lo "
                "que ganan y lo que caen. El color dice si cayó más o "
                f"menos que la típica. Las de menos de {ANIOS_CONFIANZA} años llevan ⚠️ *poca "
                "historia*, y su riesgo de pérdida se acerca al típico: con pocos años no se sabe "
                "bien cuánto pueden perder.",
        "top2": "Todas, ordenadas por puntaje de seguridad. Cuenta completo con "
                f"{ANIOS_CONFIANZA} años o más; con la mitad de años, la mitad del puntaje.",
        "top3": "Solo empresas, ordenadas por ganancia al año.",
    }
    for clave_top, texto_top in explicacion_tops.items():
        enlace_top(clave_top)
        st.markdown(texto_top)

with st.expander("🔬 Las fórmulas (para quien quiera revisarlas)"):
    # Debajo de cada fórmula va qué significa cada símbolo (27/11/2026).
    st.markdown("**Rendimiento de un mes**: precio del mes contra el del mes anterior. El de un "
                "**año** junta sus 12 meses (da lo mismo que diciembre contra diciembre; solo "
                "años con sus 12 meses):")
    st.latex(r"r_m = \frac{P_m}{P_{m-1}} - 1 \qquad "
             r"r_{\mathrm{anual}} = \prod_{m=1}^{12} (1 + r_m) - 1")
    simbolos([
        ("rₘ", "rendimiento del mes m (0.05 = 5 %)."),
        ("Pₘ y Pₘ₋₁", "precio al cierre del mes m y al cierre del mes anterior."),
        ("r anual", "rendimiento del año completo."),
        ("∏", "multiplica los 12 valores (1 + rₘ), de enero (m = 1) a diciembre (m = 12)."),
    ])
    st.markdown("**En pesos y sin inflación**, igual por mes y por año:")
    st.latex(r"r_{\mathrm{pesos}} = (1 + r)(1 + \Delta) - 1 \qquad "
             r"r_{\mathrm{real}} = \frac{1 + r_{\mathrm{pesos}}}{1 + \pi} - 1")
    simbolos([
        ("r", "rendimiento en su propia moneda (dólares, euros, libras o yenes)."),
        ("Δ (delta)", "cuánto subió o bajó esa moneda contra el peso en el mismo mes o año."),
        ("r pesos", "el rendimiento ya pasado a pesos."),
        ("π (pi)", "la inflación de México en ese mes o año."),
        ("r real", "el rendimiento en pesos y ya sin inflación: es el que usa todo el análisis."),
    ])
    st.markdown("**CETES**: Banxico publica una tasa anual simple en base 360. Como al vencer se "
                "reinvierte, se pasó a tasa efectiva. El año usa el promedio de sus subastas; el "
                "mes, la tasa efectiva promedio del mes, llevada a un mes:")
    st.latex(r"e = \left(1 + i \cdot \frac{d}{360}\right)^{365/d} - 1 \qquad "
             r"r_m = (1 + e)^{1/12} - 1")
    simbolos([
        ("i", "tasa anual que publica Banxico en la subasta (0.10 = 10 %)."),
        ("d", "plazo del CETE en días: 28, 91, 182 o 364."),
        ("365/d", "cuántas veces se reinvierte en un año (con 28 días, unas 13 veces)."),
        ("e", "tasa efectiva: lo que se gana en un año si se reinvierte cada vez que vence."),
        ("rₘ", "rendimiento de un mes: el exponente 1/12 reparte la tasa efectiva entre los 12 "
               "meses."),
    ])
    st.markdown("**Bonos de EE.UU.** (FRED publica la tasa de cada mes, no un precio, así que el "
                "rendimiento se estima). T-Bill a 3 meses: r = i ÷ 12, con i = su tasa anual. "
                "Bono a 10 años y bonos de empresas, con la fórmula de Damodaran:")
    st.latex(r"P = \frac{Y_0}{Y_1}\left(1 - (1 + Y_1)^{-10}\right) + (1 + Y_1)^{-10} \qquad "
             r"r_m = (P - 1) + \frac{Y_0}{12}")
    simbolos([
        ("Y₀, Y₁", "tasa de interés del bono el mes anterior y este mes (0.04 = 4 %)."),
        ("10", "años del bono, el plazo de la fórmula (también para los bonos de empresas)."),
        ("P", "precio estimado del bono al final del mes, si al inicio valía 1: si la tasa sube, "
              "el precio baja."),
        ("P − 1", "lo que ganó o perdió el precio en el mes."),
        ("Y₀ ÷ 12", "el interés que pagó el bono en ese mes."),
    ])
    st.markdown("**Ganancia al año** (promedio geométrico) y **volatilidad** (desviación "
                "estándar de los meses, llevada a un año):")
    st.latex(r"g = \left(\prod_{t=1}^{n} (1 + r_t)\right)^{1/n} - 1 \qquad "
             r"\sigma = \sqrt{12} \sqrt{\frac{1}{k-1} \sum_{m=1}^{k} (r_m - \bar{r})^2}")
    simbolos([
        ("g", "ganancia al año, ya sin inflación y con interés compuesto."),
        ("n, rₜ", "número de años y rendimiento real del año t."),
        ("∏ y la potencia 1/n", "multiplican los n años y sacan su raíz n: el crecimiento "
                                "parejo de cada año que lleva al mismo resultado final."),
        ("σ (sigma)", "volatilidad."),
        ("k, rₘ, r̄", "número de meses, rendimiento real del mes m y promedio de todos los meses."),
        ("Σ (suma)", "suma los k meses."),
        ("√12", "lleva la medida de un mes a un año."),
    ])
    st.markdown("**Riesgo de pérdida** (semidesviación contra 0 de los meses, llevada a un año):")
    st.latex(r"\sigma_{-} = \sqrt{12} \sqrt{\frac{1}{k-1} \sum_{m=1}^{k} \min(r_m, 0)^2}")
    simbolos([
        ("σ₋ (sigma menos)", "riesgo de pérdida."),
        ("min(rₘ, 0)", "el rendimiento del mes si perdió; si ganó, cuenta como 0. Por eso subir "
                       "mucho no lo aumenta."),
        ("k, Σ, √12", "igual que en la volatilidad."),
    ])
    st.markdown(f"**Riesgo de pérdida usado** para ordenar el Top 1 y para el semáforo: con "
                f"{MESES_CONFIANZA} meses ({ANIOS_CONFIANZA} años) o más es el mismo; con menos, se "
                "mezcla con el típico:")
    st.latex(r"\sigma_{-}^{\mathrm{usado}} = \frac{a \cdot \sigma_{-} + (N - a) \cdot T}{N}"
             .replace("N", str(MESES_CONFIANZA)))
    simbolos([
        ("σ₋ usado", "el riesgo de pérdida con el que se ordena."),
        ("a", f"meses de datos, hasta {MESES_CONFIANZA}: a = min(k, {MESES_CONFIANZA})."),
        ("T", f"riesgo de pérdida típico, la mediana de todas las inversiones ({tipico:.2f} %)."),
        (f"{MESES_CONFIANZA}", f"{ANIOS_CONFIANZA} años en meses: con esos datos ya se confía en "
                               "su propio riesgo."),
    ])
    st.markdown("**Contra CETES** y **relación entre ganancia y riesgo** (una variante del índice "
                "de Sortino):")
    st.latex(r"v = g - g_{\mathrm{CETES}} \qquad \frac{v}{\sigma_{-}^{\mathrm{usado}}}")
    simbolos([
        ("v", "lo que ganó de más (o de menos) que CETES al año; en finanzas se mide en «puntos»."),
        ("g CETES", "ganancia al año de CETES 28 en los mismos años."),
        ("v ÷ σ₋ usado", "la relación entre ganancia y riesgo, que ordena el Top 1."),
    ])
    st.markdown("**Caída máxima**:")
    st.latex(r"\min_t \left(\frac{V_t}{\max_{s \le t} V_s} - 1\right)")
    simbolos([
        ("Vₜ", "valor acumulado al mes t, empezando en 1 (1.25 = ganó 25 % desde el inicio)."),
        ("máx Vₛ (con s ≤ t)", "el valor más alto que tuvo hasta ese mes."),
        ("Vₜ ÷ máximo − 1", "qué tan abajo de su punto más alto estaba ese mes."),
        ("mín", "la peor de esas caídas."),
    ])
    st.markdown("**Puntaje de seguridad** (ordena el Top 2):")
    st.latex(r"\frac{p_1 + p_2 + p_3 + p_4}{4} \times \frac{\min(k, N)}{N}".replace(
        "N", str(MESES_CONFIANZA)))
    simbolos([
        ("p₁ a p₄", "percentiles de 0 a 100 (100 = la más segura) de la volatilidad, los meses "
                    "con pérdida, el peor mes y la caída máxima."),
        ("k", "meses de datos."),
        (f"min(k, {MESES_CONFIANZA}) ÷ {MESES_CONFIANZA}",
         f"la confianza: 1 con {ANIOS_CONFIANZA} años o más; con la mitad de los meses, 0.5."),
    ])

with st.expander("🔥 Cómo se calcularon los mapas de calor (detalle técnico)"):
    correlaciones = tabla("correlaciones_inversiones")
    todas = correlaciones[correlaciones["clave_a"] < correlaciones["clave_b"]]  # cada pareja 1 vez
    mismo_signo = (todas["pearson"] * todas["spearman"] > 0).mean() * 100
    diferencia = (todas["pearson"] - todas["spearman"]).abs().mean()
    st.markdown(
        f"- Cada cuadro es la **correlación de Pearson** de los rendimientos reales de cada mes "
        f"(en pesos y sin inflación), solo con parejas que tienen al menos **{MINIMO_MESES_MAPAS} "
        f"meses** ({MINIMO_ANIOS_MAPAS} años) en común. Va de -1 (se mueven al revés) a +1 (se "
        f"mueven juntas).\n"
        f"- Como comprobación se calculó también la de **Spearman** (usa el orden de los meses, "
        f"no los valores, y le afectan menos los meses extremos). Coinciden en el signo en el "
        f"**{mismo_signo:.0f} %** de las parejas del mapa A, con una diferencia promedio de "
        f"**{diferencia:.2f}**.\n"
        "- Solo aparece **CETES 28**: los otros plazos (91, 182 y 364 días) se mueven casi "
        "igual que él y repetirían la misma información.\n"
        "- Las bolsas de la OCDE dan el promedio de cada mes, no el precio del último día: eso "
        "suaviza un poco su relación con las demás.\n"
        "- Las frases usan estos cortes: 0.7 o más \"casi siempre se mueven juntas\"; de 0.4 a "
        "0.7 \"suelen moverse juntas\"; -0.4 o menos \"cuando una sube, la otra suele bajar\"; "
        "lo demás \"no tienen mucha relación\".")
    st.latex(r"\rho = \frac{\sum (x_t - \bar{x})(y_t - \bar{y})}"
             r"{\sqrt{\sum (x_t - \bar{x})^2} \sqrt{\sum (y_t - \bar{y})^2}}")
    simbolos([
        ("ρ (rho)", "la correlación de Pearson de las dos inversiones, de −1 a +1."),
        ("xₜ, yₜ", "rendimiento real de cada una en el mes t."),
        ("x̄, ȳ", "el promedio de cada una en sus meses en común."),
        ("Σ", "suma todos los meses en común."),
    ])

# ======================================================================
# 4. Calidad de los datos
# ======================================================================
st.header("🧹 4. Calidad de los datos")
st.markdown("Antes de calcular nada, cada fuente pasó por una limpieza con una regla: **no se "
            "inventó ni se rellenó ningún dato**. Lo que faltaba se dejó vacío o se excluyó, y se "
            "anotó por qué. Los archivos descargados nunca se modificaron.")
vacios = sum(f["nulos_eliminados"] for f in fuentes)
duplicados = sum(f["duplicados_exactos"] + f["duplicados_llave"] for f in fuentes)
corregidas = [x for f in fuentes for x in f["correcciones_escala"]]
raros = sum(len(f["sospechosos"]) for f in fuentes)
tarjetas = st.columns(5)
tarjetas[0].metric("Filas revisadas", f"{filas_leidas:,}", border=True,
                   help="Filas de los archivos descargados que leyó la limpieza.")
tarjetas[1].metric("Vacíos eliminados", f"{vacios:,}", border=True,
                   help="Filas sin el dato principal; por ejemplo, semanas en que no hubo "
                        "subasta de un plazo de CETES.")
tarjetas[2].metric("Duplicados eliminados", f"{duplicados:,}", border=True,
                   help="En cada fuente se buscaron filas idénticas y filas repetidas (la misma "
                        "inversión en la misma fecha).")
tarjetas[3].metric("Empresas con precios corregidos", f"{len(corregidas):,}", border=True,
                   help="Precios de Yahoo con saltos falsos: libras en vez de peniques o "
                        "divisiones de acciones sin ajustar.")
tarjetas[4].metric("Valores raros revisados", f"{raros:,}", border=True,
                   help="Subidas enormes en un año que podrían ser errores. No se borraron: "
                        "quedaron anotadas para revisarlas.")

explicar_columnas([
    ("Fuente", "De dónde vienen los datos: el sitio y qué datos se tomaron de él."),
    ("Filas leídas", "Cuántos renglones tenían los archivos descargados."),
    ("Filas limpias", "Cuántos renglones quedaron después de limpiar. Pueden ser más o menos que "
                      "los leídos, porque algunas tablas cambian de forma (por ejemplo, la de "
                      "Damodaran pasa de ancha a larga) o se juntan renglones."),
    ("Vacíos eliminados", "Renglones que no tenían el dato principal y se quitaron."),
    ("Duplicados eliminados", "Renglones repetidos que se quitaron (idénticos, o la misma "
                              "inversión en la misma fecha)."),
    ("Motivos de exclusión", "Cuántas razones distintas hubo para dejar datos fuera. Ábrelas abajo, "
                             "en cada fuente."),
])
st.markdown("| Fuente | Filas leídas | Filas limpias | Vacíos eliminados | Duplicados eliminados "
            "| Motivos de exclusión |\n|---|---:|---:|---:|---:|---:|\n" + "\n".join(
                f"| {md(f['fuente'])} | {miles(f['filas_leidas'])} | {miles(f['filas_limpias'])} "
                f"| {miles(f['nulos_eliminados'])} "
                f"| {miles(f['duplicados_exactos'] + f['duplicados_llave'])} "
                f"| {len(f['excluidos'])} |" for f in fuentes))
st.caption("Abre cada fuente para ver qué se hizo y por qué.")

for f in fuentes:
    with st.expander(f"🔍 {f['fuente']}"):
        if f["excluidos"]:
            st.markdown("**Se dejó fuera, y por qué:**")
            st.markdown("\n".join(
                f"- {md(e['motivo'])}: **{e['cantidad']:,}**. Ejemplos: "
                f"{md(', '.join(e['ejemplos'][:4]))}{', …' if e['cantidad'] > 4 else ''}"
                for e in f["excluidos"]))
        if f["correcciones_escala"]:
            st.markdown("**Precios corregidos por errores de escala** (cada mes corregido está en "
                        "`correcciones_precios.csv`):")
            explicar_columnas([
                ("Empresa", "El código de la empresa en la bolsa (.L = Londres, .T = Tokio, "
                            ".DE = Alemania)."),
                ("Meses corregidos", "Meses cuyo precio venía en una escala equivocada y se "
                                     "corrigieron."),
                ("Factor", "Por cuánto estaba multiplicado el precio equivocado. Por ejemplo, ×100 "
                           "= venía en libras en vez de peniques."),
                ("Meses recortados", "Meses que se quitaron porque el precio dio un salto enorme "
                                     "que nunca regresó y no se sabe qué parte está bien."),
                ("Recorte hasta", "El último mes que se quitó; se usa lo que viene después."),
                ("Años excluidos", "Años que se dejaron fuera porque su precio de diciembre seguía "
                                   "sin cuadrar."),
            ])
            st.dataframe(
                [{"Empresa": x["clave"], "Meses corregidos": x["meses_corregidos"],
                  "Factor": x["factores"], "Meses recortados": x["meses_recortados"],
                  "Recorte hasta": x["recorte_hasta"],
                  "Años excluidos": x["anios_no_confiables"]} for x in f["correcciones_escala"]],
                hide_index=True, width="stretch")
        if f["sospechosos"]:
            st.markdown("**Valores raros que se dejaron, para revisarlos:**")
            st.caption(md(" · ".join(f["sospechosos"])))
        if f["notas"]:
            st.markdown("**Notas y decisiones:**")
            st.markdown("\n".join(f"- {md(n)}" for n in f["notas"]))
        if f["archivos"]:
            st.caption("Archivos que generó: " + ", ".join(
                f"{a['nombre']} ({a['filas']:,} filas)" for a in f["archivos"]))
st.caption(f"Resumen generado por la limpieza el {resumen['generado']}. El detalle completo está "
           "en data/limpio/reporte_limpieza.md.")

# ======================================================================
# 5 y 6. Limitaciones y consideraciones éticas
# ======================================================================
st.header("⚠️ 5. Limitaciones")
st.markdown("\n".join(f"- {md(t)}" for t in c["limitaciones"]))
# El bloque del error corregido del sesgo de supervivencia (canastas contra la bolsa oficial,
# 23/11/2026) se quitó el 27/11/2026, porque no ayuda a entender los resultados.
# El sesgo sigue explicado en la primera limitación, con los mismos
# números (conclusiones.sesgo_supervivencia, que arma frase_sesgo()).

st.header("🤝 6. Consideraciones éticas")
eticas = list(c["consideraciones_eticas"]) + [
    "Antes de leer Wikipedia, FRED y la página de Damodaran, el programa revisa su robots.txt (las "
    "reglas que cada sitio pone para los programas automáticos) y se detiene si no lo permiten.",
    "En MongoDB Atlas solo se guardan resultados calculados: ni los datos descargados, ni los "
    "precios mensuales de Yahoo Finance, ni la tabla de rendimientos de cada mes, que sale de "
    "esos precios.",
]
st.markdown("\n".join(f"- {md(t)}" for t in eticas))

# ======================================================================
# 7. Fuentes
# ======================================================================
st.header("📚 7. Fuentes")
st.markdown(
    "| Fuente | Qué se tomó | Cómo se obtuvo | Condición de uso |\n"
    "|---|---|---|---|\n"
    "| [Banco de México](https://www.banxico.org.mx) | CETES a 28, 91, 182 y 364 días; dólar "
    "FIX; INPC (inflación) | API oficial (SIE), con token | Citar: \"Fuente: Banco de México\" |\n"
    "| [Banco Central Europeo](https://data.ecb.europa.eu) | Cuántos pesos, libras y yenes vale "
    "un euro | API pública | Citar: \"Fuente: Banco Central Europeo (BCE)\" |\n"
    "| [FRED, Reserva Federal de St. Louis](https://fred.stlouisfed.org) | Tasa de interés de "
    "cada mes del T-Bill a 3 meses (TB3MS), del bono del Tesoro a 10 años (GS10) y de los bonos "
    "de empresas Baa (BAA); con ellas se estima el rendimiento de cada mes | Archivo CSV público "
    "(se revisó su robots.txt) | Citar: \"FRED, Federal Reserve Bank of St. Louis\"; BAA © "
    "Moody's |\n"
    "| [Damodaran, NYU Stern](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/"
    "histretSP.html) | Rendimientos anuales del S&P 500, el oro y los bonos de EE.UU., **solo "
    "para comprobar** los datos mensuales | Tabla de su página (se revisó su robots.txt) "
    "| Citar: \"Damodaran, NYU Stern\" |\n"
    "| [OCDE](https://www.oecd.org) | Índices de las bolsas de México, EE.UU., Reino Unido, "
    "Alemania, zona euro y Japón (solo precio, sin dividendos; el valor de cada mes es el "
    "promedio del mes) | API pública "
    "| Licencia CC BY 4.0 |\n"
    "| [Wikipedia](https://en.wikipedia.org) | Empresas que hoy forman el S&P 500, IPC, FTSE "
    "100, DAX, EURO STOXX 50 y Nikkei 225, con su sector | Páginas de cada índice (se revisó su "
    "robots.txt) | Licencia CC BY-SA 4.0 |\n"
    "| [Yahoo Finance](https://finance.yahoo.com) | Precios mensuales de las empresas, de "
    "bitcoin, del S&P 500 con dividendos (^SP500TR) y del oro (fondo GLD, desde noviembre de "
    "2004), ajustados por dividendos | Librería yfinance: datos mensuales, en lotes de 25 "
    "con pausas de 5 a 10 s | Uso académico autorizado por el docente; no se redistribuye |")
# 25/11/2026: se aclara porque el precio ajustado no es el que tuvo la acción ese día.
st.caption("📌 Los precios de Yahoo están ajustados por dividendos y divisiones de acciones: no "
           "son el precio que tenía la acción cada año, pero sí dan la ganancia real de quien "
           "la tenía.")
