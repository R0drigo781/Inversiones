"""
TABLERO: inversiones con mayor ganancia y menor riesgo (desde 2001)
===================================================================
Página web para una persona sin conocimientos técnicos. Lee los resultados
desde MongoDB Atlas (base inversiones_u5) y los muestra con tablas y gráficas
interactivas de Plotly.

Cómo abrirlo (desde la carpeta del proyecto):
    python -m streamlit run tablero/app.py
o con doble clic en abrir_tablero.bat.

Organización:
  app.py      -> configuración, menú de secciones e indicador de origen de datos (y, desde
                 el 27/11/2026, la marca para que el navegador no traduzca la página)
  datos.py    -> lectura desde Atlas (con memoria de una hora y respaldo local)
  estilo.py   -> colores, formatos y pie de página
  paginas/    -> una sección por archivo:
                   resumen.py          1. Resumen
                   ganancia_riesgo.py  2. Ganancia contra riesgo
                   tops.py             3. Los 3 tops
                   crecimiento.py      4. ¿Cuánto valdrían $10,000?
                   mapas_calor.py      5. Mapas de calor (A: entre sí, B: contra factores)
                   buscar.py           6. Busca una inversión (ficha y cada año contra CETES)
                   como_se_hizo.py     7. ¿Cómo se hizo? (método, calidad de datos, ética, fuentes)

Cómo funciona Streamlit: cada vez que la persona mueve un control, se vuelve a
ejecutar la página de arriba a abajo. Los datos no se vuelven a pedir a Atlas
porque datos.py los guarda en memoria.
"""
import os
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))  # para importar datos y estilo
import datos  # noqa: E402
from estilo import ESTILO_TARJETAS, pie_de_pagina  # noqa: E402

# Marca la página como español y "no traducir" (ver el uso, abajo). translate="no" y la clase
# notranslate los respetan los traductores de Edge y de Google; la etiqueta meta, Chrome.
SIN_TRADUCIR = """<script>
(function () {
  var raiz = document.documentElement;
  raiz.setAttribute("lang", "es");
  raiz.setAttribute("translate", "no");
  raiz.classList.add("notranslate");
  if (!document.querySelector('meta[name="google"]')) {
    var meta = document.createElement("meta");
    meta.name = "google";
    meta.content = "notranslate";
    document.head.appendChild(meta);
  }
})();
</script>"""


def indicador_origen():
    """Muestra en el menú lateral de dónde vienen los datos y de cuándo son."""
    info = datos.estado()
    st.sidebar.divider()
    st.sidebar.markdown("**🗄️ Origen de los datos**")
    if info["atlas"]:
        lineas = [f"Base: {info['base']}"]
        if info["fecha"]:
            lineas.append(f"Cargados: {info['fecha']}")
        if info["documentos"]:
            lineas.append(f"{info['documentos']:,} documentos")
        st.sidebar.success("MongoDB Atlas ✅")
        st.sidebar.caption("  \n".join(lineas))
    elif datos.SOLO_ATLAS:
        # Dentro del .exe no hay datos locales (fase 5): la página muestra la espera y el
        # botón 🔄 Reintentar, así que aquí no se repite el botón.
        st.sidebar.info("⏳ Conectando con MongoDB Atlas…")
        st.sidebar.caption(info["motivo"])
    else:
        st.sidebar.warning("⚠️ Sin conexión a Atlas: datos locales")
        detalle = [info["motivo"]]
        if info["fecha"]:
            detalle.append(f"Datos del {info['fecha']}")
        st.sidebar.caption("  \n".join(detalle))
        if st.sidebar.button("🔄 Reintentar conexión"):
            datos.reintentar_conexion()
            st.rerun()


# El periodo sale de los datos ("2001-2025"), no de la fecha de hoy (25/11/2026).
periodo = datos.periodo()
st.set_page_config(page_title=f"Inversiones {periodo}" if periodo else "Inversiones",
                   page_icon="📈", layout="wide")
# Que el navegador no traduzca la página (27/11/2026). Streamlit la declara en inglés
# (<html lang="en">); con la traducción automática de Edge o Chrome, el navegador "traduce"
# al español los textos que ya están en español, y Streamlit truena con "NotFoundError:
# insertBefore" (pasó al abrirlo con abrir_tablero.bat). Esto dice que está en español
# y que no se traduzca. Va antes del menú para que corra lo antes posible, y en el menú
# lateral porque en la página dejaba un hueco de 16 px arriba del título.
st.sidebar.html(SIN_TRADUCIR, unsafe_allow_javascript=True)
# Títulos de las tarjetas en 2 renglones si no caben, y tarjetas parejas (27/11/2026; ver
# estilo.ESTILO_TARJETAS). Solo lleva <style>, así que Streamlit no le da espacio en la página.
st.html(ESTILO_TARJETAS)

menu = st.navigation([
    st.Page("paginas/resumen.py", title="Resumen", icon="🏠", default=True),
    st.Page("paginas/ganancia_riesgo.py", title="Ganancia contra riesgo", icon="🎯"),
    st.Page("paginas/tops.py", title="Los 3 tops", icon="🏆"),
    st.Page("paginas/crecimiento.py", title="¿Cuánto valdrían $10,000?", icon="💰"),
    st.Page("paginas/mapas_calor.py", title="Mapas de calor", icon="🔥"),
    st.Page("paginas/buscar.py", title="Busca una inversión", icon="🔎"),
    st.Page("paginas/como_se_hizo.py", title="¿Cómo se hizo?", icon="ℹ️"),
])
indicador_origen()
# Plan B (26/11/2026): si Atlas no respondió y se usan los datos de esta computadora, se
# dice arriba de cada página, no solo en el menú lateral.
info_origen = datos.estado()
if not info_origen["atlas"] and datos.RESPALDO_CSV:
    motivo_red = os.getenv("INVERSIONES_SIN_ATLAS")
    st.warning("⚠️ **No se pudo conectar a MongoDB Atlas**, así que se muestran los resultados "
               "calculados en esta computadora (son los mismos que se suben a la base de "
               "datos)." + (f" Motivo: {motivo_red}" if motivo_red else "")
               + " Cuando estés en una red que lo permita, vuelve a abrir el programa para "
               "subirlos.")
menu.run()
pie_de_pagina(datos.conclusiones()["aviso"])
