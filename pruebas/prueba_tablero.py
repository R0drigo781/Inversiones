"""
PRUEBA DEL TABLERO (sin navegador), con streamlit.testing.v1.AppTest
====================================================================
Abre las 7 páginas del tablero dentro de Python y revisa las reglas de sus
textos (por ejemplo, sin palabras técnicas fuera de la sección 7). Tarda 1-2 minutos.

Uso, desde la carpeta del proyecto:
  .venv\\Scripts\\python pruebas/prueba_tablero.py            -> con MongoDB Atlas
  .venv\\Scripts\\python pruebas/prueba_tablero.py respaldo   -> sin Atlas (MONGODB_URI=""),
                                                               con los CSV locales
  .venv\\Scripts\\python pruebas/prueba_tablero.py solo_atlas -> como dentro del .exe
                                       (INVERSIONES_SOLO_ATLAS=1), con Atlas: las mismas revisiones
  .venv\\Scripts\\python pruebas/prueba_tablero.py espera     -> como dentro del .exe y sin Atlas
                                       (fase 5, 25/11/2026): las 7 páginas muestran "⏳ Conectando
                                       con la base de datos" y el botón 🔄 Reintentar; luego se pone
                                       la dirección real de Atlas (del .env, sin imprimirla), se
                                       presiona el botón y el Resumen debe cargar

Al final imprime "RESULTADO: TODO OK" o cuántas fallas hubo.

Detalles que costó descubrir (24/11/2026):
  - Los textos se sacan del proto de cada elemento (at._tree). Las listas de opciones y los
    datos de las gráficas traen nombres de empresas como "Pearson plc": se quitan las
    "options:" y "pearson plc" antes de buscar la palabra "Pearson".
  - Las fórmulas de st.latex empiezan con "$$" y no cuentan como "$" sin escapar.
  - Para elegir una inversión en la ficha se usa at.session_state["buscar_inversion"];
    set_value() en ese selectbox falla porque usa format_func.
  - Los vínculos a los tops (st.page_link) aparecen como 'query_string: "top=...'.

Si cambian los resultados del análisis (Bimbo, Apple...), actualiza los números de abajo.
"""
import json
import os
import re
import sys
from pathlib import Path

MODO = sys.argv[1] if len(sys.argv) > 1 else "atlas"
if MODO not in ("atlas", "respaldo", "solo_atlas", "espera"):
    sys.exit(f"Modo desconocido: {MODO}. Opciones: atlas, respaldo, solo_atlas, espera.")
if MODO in ("respaldo", "espera"):
    os.environ["MONGODB_URI"] = ""   # sin Atlas
if MODO in ("solo_atlas", "espera"):
    os.environ["INVERSIONES_SOLO_ATLAS"] = "1"   # como dentro del .exe: sin respaldo local

from google.protobuf import text_format  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

PROYECTO = Path(__file__).resolve().parents[1]
APP = str(PROYECTO / "tablero" / "app.py")  # ruta absoluta
PAGINAS = ["resumen", "ganancia_riesgo", "tops", "crecimiento", "mapas_calor", "buscar",
           "como_se_hizo"]
fallas = []


def revisar(cond, texto):
    """Imprime OK o FALLA y guarda las fallas para el resultado final."""
    print(("  OK    " if cond else "  FALLA ") + texto)
    if not cond:
        fallas.append(texto)


def en_grafica(frase, texto):
    """True si la frase está en el texto, también dentro de los datos de una gráfica de
    Plotly, que llegan con los acentos codificados ("Años" -> "A\\u00f1os"; 27/11/2026)."""
    codificada = json.dumps(frase)[1:-1]
    return any(f in texto for f in (frase, codificada, codificada.replace("\\", "\\\\")))


def nodos(nodo):
    """Recorre todos los elementos de la página (árbol de AppTest)."""
    yield nodo
    hijos = getattr(nodo, "children", None)
    if isinstance(hijos, dict):
        for h in hijos.values():
            yield from nodos(h)


def textos(at):
    """Todos los textos de la página, uno por elemento (sacados de su proto)."""
    salida = []
    for n in nodos(at._tree):
        proto = getattr(n, "proto", None)
        if proto is not None and not getattr(n, "children", None):
            texto = text_format.MessageToString(proto, as_utf8=True)
            texto = re.sub(r'options: "(?:[^"\\]|\\.)*"\n?', "", texto)  # listas de opciones
            salida.append(texto)
    # Los títulos de los desplegables (st.expander) no son hojas del árbol: se agregan aparte
    # (27/11/2026, para revisar "Conceptos clave").
    salida += [f'expander: "{e.label}"' for e in at.expander]
    return salida


def abrir(pagina):
    """Abre la app y cambia a una página."""
    at = AppTest.from_file(APP, default_timeout=180)
    at.run()
    at.switch_page(f"paginas/{pagina}.py")
    at.run()
    return at


def sin_dos_pesos(lista):
    """Textos con dos o más "$" sin escapar (Streamlit los leería como fórmula)."""
    malos = []
    for t in lista:
        for m in re.findall(r'(?:body|value|label): "((?:[^"\\]|\\.)*)"', t):
            limpio = m.replace(r"\\$", "")
            if limpio.startswith("$$"):  # fórmulas de st.latex
                continue
            if limpio.count("$") >= 2:
                malos.append(m[:90])
    return malos


def prueba_espera():
    """Modo "espera": como dentro del .exe y sin Atlas (fase 5). Devuelve 0 si todo salió bien."""
    print(f"=== Modo: {MODO} (solo Atlas y sin conexión, como el .exe sin internet)")
    for p in PAGINAS:
        at = abrir(p)
        t = "\n".join(textos(at))
        revisar(not at.exception, f"{p}: abre sin excepciones {[e.value for e in at.exception][:1]}")
        revisar("Conectando con la base de datos" in t, f"{p}: muestra la espera")
        revisar(any(b.label == "🔄 Reintentar" for b in at.button), f"{p}: botón 🔄 Reintentar")
        revisar("datos locales" not in t and "😕" not in t, f"{p}: sin 'datos locales' ni '😕'")
        revisar("Conectando con MongoDB Atlas" in t, f"{p}: el menú lateral dice que está conectando")

    # Atlas "regresa": se pone su dirección real (sin imprimirla) y se presiona 🔄 Reintentar.
    from dotenv import dotenv_values
    uri = dotenv_values(PROYECTO / ".env").get("MONGODB_URI")
    revisar(bool(uri), "hay MONGODB_URI en el .env para la prueba de regreso")
    if uri:
        at = abrir("resumen")
        os.environ["MONGODB_URI"] = uri
        at.button(key="reintentar_pagina").click().run()
        t = "\n".join(textos(at))
        revisar(not at.exception and "Comparamos" in t
                and "Conectando con la base de datos" not in t,
                "al volver Atlas, 🔄 Reintentar carga el Resumen")
        revisar("MongoDB Atlas ✅" in t, "al volver Atlas, el menú lateral dice 'MongoDB Atlas ✅'")
    print("\nRESULTADO:", "TODO OK" if not fallas else f"{len(fallas)} FALLAS")
    return 1 if fallas else 0


def main():
    """Corre las revisiones del modo elegido (MODO). En "espera", prueba_espera(); en los
    demás, las 7 páginas con las reglas del docstring del módulo. Regresa 0 si todo salió bien."""
    if MODO == "espera":
        return prueba_espera()
    print(f"=== Modo: {MODO}")
    todo = {}
    # 1, 2 y 6: las 7 páginas abren, sin "$" sin escapar y sin "None" suelto
    for p in PAGINAS:
        at = abrir(p)
        t = textos(at)
        todo[p] = "\n".join(t)
        revisar(not at.exception, f"{p}: abre sin excepciones {[e.value for e in at.exception][:1]}")
        revisar(not sin_dos_pesos(t), f"{p}: sin dos '$' sin escapar {sin_dos_pesos(t)[:2]}")
        nones = [x for x in t if re.search(r'(body|value): "None', x)]
        revisar(not nones, f"{p}: ningún 'None' en pantalla")

    # 7, 8 y 9: palabras que no deben aparecer
    for p, txt in todo.items():
        bajo = txt.lower().replace("pearson plc", "")  # empresa británica, no la medida
        for frase in ["poder de compra", "pesos de hoy", "ventaja injusta", "menos fuerte",
                      "más fuerte", "subidas grandes no cuentan"]:
            revisar(frase not in bajo, f"{p}: no dice '{frase}'")
        if p != "como_se_hizo":
            for frase in ["desviación estándar", "pearson", "spearman", "canasta"]:
                revisar(frase not in bajo, f"{p}: no dice '{frase}'")
        if p not in ("resumen", "como_se_hizo"):
            revisar("subir mucho" not in bajo, f"{p}: no dice 'subir mucho'")
        if p != "como_se_hizo":
            revisar("supervivencia" not in bajo, f"{p}: no menciona el sesgo de supervivencia")
        # 26/11/2026 (análisis mensual): el riesgo se mide por mes y el Top 1 cambió de nombre.
        revisar("años malos" not in bajo, f"{p}: no dice 'años malos' (el riesgo es por mes)")
        revisar("gana más, asusta menos" not in bajo, f"{p}: sin el nombre viejo del Top 1")
        # 27/11/2026: "puntos" es lenguaje técnico; solo en la sección 7.
        # Se quitan antes los usos que no son la diferencia contra CETES.
        if p != "como_se_hizo":
            limpio = bajo
            for permitido in ["cada punto es una inversión", "punto más alto", "puntos grandes",
                              "sobre un punto"]:
                limpio = limpio.replace(permitido, "")
            revisar("punto" not in limpio, f"{p}: no dice 'punto(s)'")

    # Textos acordados en las revisiones visuales
    r = todo["resumen"]
    revisar("Ojo" not in r, "resumen: sin recuadro 'Ojo'")
    revisar("dato de apoyo para tomar decisiones" in r, "resumen: nota de la volatilidad")
    # 27/11/2026: se quitaron "Explora los 3 tops" y el vínculo de "Conceptos clave".
    revisar(r.count('query_string: "top=') == 0, "resumen: sin vínculos a los tops")
    revisar("cayó más que" in r, "resumen: 🟡 dice 'cayó más que'")
    revisar("cayeron menos" in todo["ganancia_riesgo"], "sección 2: dice 'cayeron menos'")
    revisar("Escala para grandes diferencias" in todo["crecimiento"],
            "sección 4: interruptor con texto completo")
    revisar(todo["tops"].count("Buscar por nombre (escribe para buscar)") == 3,
            "tops: 3 listas para buscar")
    revisar("Solo cuentan los meses con pérdida." in todo["tops"],
            "tops: descripción corta del riesgo de pérdida")
    revisar(todo["como_se_hizo"].count('query_string: "top=') == 3,
            "sección 7: 3 vínculos a los tops")
    # 27/11/2026 (segunda revisión visual): se quitó el recuadro de la inflación y el aviso
    # invita a investigar más.
    revisar("¿Por qué la inflación casi no se relaciona" not in todo["mapas_calor"]
            and "te invitamos a investigar más" in todo["mapas_calor"]
            and "se basan en un conjunto de datos (los meses de 2001 a 2025)" in todo["mapas_calor"],
            "sección 5: sin el recuadro de la inflación y con el aviso nuevo")
    # Versión mensual (26/11/2026, M5)
    revisar("Mejor relación entre ganancia y riesgo" in todo["tops"], "tops: nombre nuevo del Top 1")
    revisar("puede tener muy buena relación, pero cayó más que la típica" in todo["tops"],
            "tops: frase del color en el Top 1")
    revisar("Meses con pérdida" in todo["tops"] and "Peor mes" in todo["tops"],
            "tops: el Top 2 muestra meses con pérdida y peor mes")
    revisar("en un mes normal" in r, "resumen: ejemplos del riesgo por mes")
    # Primera revisión visual (27/11/2026)
    revisar("Conceptos clave" in r and "¿Qué significan la" not in r,
            "resumen: el desplegable se llama 'Conceptos clave'")
    revisar("¿Por qué mes a mes?" not in r and "Explora los 3 tops" not in r
            and "Ver arriba" not in r,
            "resumen: sin Constellation, sin 'Explora los 3 tops' y sin 'Ver arriba'")
    revisar(r.count("más que CETES") >= 2, "resumen: tarjetas con '% más que CETES'")
    revisar("mantener el dinero seguro" in todo["tops"] and "sin sustos" not in todo["tops"],
            "tops: frase nueva de las 3 formas")
    revisar("Relación entre ganancia y riesgo" in todo["tops"],
            "tops: el orden del Top 1 se llama 'Relación entre ganancia y riesgo'")
    revisar("No se dibujan porque no tienen datos" not in todo["crecimiento"],
            "sección 4: al abrir se ven las 3 líneas (el oro también)")
    revisar("Basado en" in todo["mapas_calor"] and " meses (" in todo["mapas_calor"],
            "sección 5: los mapas dicen cuántos meses en común")
    revisar("FRED" in todo["como_se_hizo"] and "7 sitios" in todo["como_se_hizo"],
            "sección 7: FRED en las fuentes y 7 sitios")
    revisar("solo para comprobar" in todo["como_se_hizo"],
            "sección 7: Damodaran solo para comprobar")
    # Segunda revisión visual (27/11/2026)
    revisar("Una 🔴 puede ser muy tranquila" in todo["tops"], "tops: frase del color en el Top 2")
    m5 = todo["mapas_calor"]
    revisar("se mueven un poco al revés" in m5 and "aunque su relación es débil" in m5,
            "sección 5: 'al revés' con las más contrarias y su nota")
    revisar("mes con mes" in m5 and "año con año" not in m5 and "ese año" not in m5
            and "los años en que" not in m5, "sección 5: los textos dicen 'mes'")
    revisar(en_grafica("Gana más y cae menos", todo["ganancia_riesgo"])
            and "asusta menos" not in todo["ganancia_riesgo"],
            "sección 2: la esquina dice 'Gana más y cae menos'")
    t7 = todo["como_se_hizo"]
    revisar(t7.count("➜") == 4 and "1. Fuentes" in t7 and "6. Tablero" in t7,
            "sección 7: el camino en 2 renglones de 3 (4 flechas) y numerado")
    # Cuarta tanda (27/11/2026): qué significa cada símbolo de las fórmulas, y sin el bloque del
    # error de las canastas (el sesgo sigue en la primera limitación).
    revisar(all(f in t7 for f in ["precio al cierre del mes m", "plazo del CETE en días",
                                  "años del bono, el plazo de la fórmula",
                                  "riesgo de pérdida típico, la mediana",
                                  "la correlación de Pearson de las dos inversiones"]),
            "sección 7: las fórmulas dicen qué significa cada símbolo")
    revisar("Un error que encontramos" not in t7 and "Sesgo de supervivencia" in t7,
            "sección 7: sin el bloque del error de las canastas y con el sesgo en las limitaciones")
    for p, txt in todo.items():
        revisar('setAttribute(\\"translate\\", \\"no\\")' in txt
                or 'setAttribute("translate", "no")' in txt,
                f"{p}: lleva la marca para no traducir la página")
        # Tarjetas: el título pasa de renglón en vez de cortarse (27/11/2026). Que se vea bien
        # lo revisa ver_paginas.py en Edge; aquí solo que el estilo esté en la página.
        revisar("stMetricLabel" in txt and "white-space: normal" in txt,
                f"{p}: lleva el estilo de las tarjetas")
    revisar("Es la referencia" in todo["crecimiento"],
            "sección 4: la tarjeta de CETES dice 'Es la referencia'")

    # Tops: 50 lugares -> nota de la gráfica; buscar Bimbo y Apple
    at = abrir("tops")
    at.selectbox(key="n_top1").set_value(50).run()
    revisar("solo puede mostrar 25" in "\n".join(textos(at)), "tops: nota con 50 lugares")
    at.multiselect(key="buscar_top1").set_value(["Grupo Bimbo", "Apple Inc."]).run()
    lugares = sorted(at.dataframe[0].value["lugar"].tolist())
    revisar(lugares == [13, 308], f"tops: Bimbo 308 y Apple 13 ({lugares})")
    # Vínculo ?top=top2
    at = AppTest.from_file(APP, default_timeout=180)
    at.query_params["top"] = "top2"
    at.run()
    at.switch_page("paginas/tops.py")
    at.query_params["top"] = "top2"
    at.run()
    revisar(not at.exception, "tops: abre con ?top=top2")

    # Sección 4: escala grande con marcas de texto ("$10 mil", "$1 millón")
    at = abrir("crecimiento")
    at.toggle[0].set_value(True).run()
    t = "\n".join(textos(at))
    revisar(not at.exception and ("millón" in t or " mil" in t), "sección 4: escala grande con marcas")

    # 3: ficha de Bimbo (se abre por defecto) y de Apple
    at = abrir("buscar")
    t = "\n".join(textos(at))
    revisar("8.51" in t, "Bimbo: 8.51 %")
    revisar("77,082" in t, "Bimbo: $77,082")
    revisar("lugar 308 de 938" in t, "Bimbo: lugar 308 en el Top 1")
    revisar("Cambio de su moneda" not in t, "Bimbo: oculta la columna de moneda")
    revisar(t.count('query_string: "top=') == 0
            and "Top 1 · Mejor relación entre ganancia y riesgo:** lugar 308" in t,
            "Bimbo: lugares en los tops como texto, sin vínculos")
    revisar("Cada año se calcula" not in t, "Bimbo: sin fórmulas en la tabla año por año")
    revisar("Meses con pérdida" in t and "Peor mes (julio de 2002)" in t and "Mejor año" not in t,
            "Bimbo: tarjetas de meses con pérdida y peor mes, sin 'Mejor año'")
    # 27/11/2026: las tarjetas ya no se cortan ("al año" y "años" van en el título).
    revisar('label: "Contra CETES (al año)"' in t and 'body: "+6.18 %"' in t,
            "Bimbo: tarjeta 'Contra CETES (al año)' = +6.18 %")
    revisar('label: "Años que le ganó a CETES"' in t and 'body: "15 de 25"' in t,
            "Bimbo: tarjeta 'Años que le ganó a CETES' = 15 de 25")
    revisar(en_grafica("Años de crisis", t), "Bimbo: el gris de las crisis está en la leyenda")
    at = AppTest.from_file(APP, default_timeout=180)
    at.run()
    at.switch_page("paginas/buscar.py")
    at.session_state["buscar_inversion"] = "AAPL"
    at.run()
    t = "\n".join(textos(at))
    revisar("lugar 13 de 938" in t, "Apple: lugar 13 en el Top 1")
    revisar("Cambio de su moneda" in t, "Apple: muestra la columna de moneda")

    # 4: sección 7, Apple 2024 de dólares a pesos y a real
    t = todo["como_se_hizo"]
    revisar("60.58" in t and "54.09" in t, "sección 7: Apple 2024 60.58 % y 54.09 %")

    print("\nRESULTADO:", "TODO OK" if not fallas else f"{len(fallas)} FALLAS")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
