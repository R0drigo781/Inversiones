"""
Conclusiones en palabras sencillas, armadas a partir de los resultados.

Ninguna frase lleva números escritos a mano: todos salen de las tablas del
análisis, así que si los datos cambian, las conclusiones cambian solas. main.py
las guarda en data/analisis/datos/conclusiones.json para que el tablero las lea
(desde el 28/11/2026 este módulo solo las arma: no escribe archivos).

El apartado "sesgo_supervivencia" es solo un ejemplo para explicar el sesgo: compara
el promedio de las empresas que HOY están en el IPC contra la bolsa mexicana
oficial. Ese promedio NO es una inversión del análisis (por eso ya no hay canastas).
Si no hay empresas del IPC para armarlo, queda en None y la limitación se escribe
sin el ejemplo (30/11/2026): el análisis no se detiene por un ejemplo.
"""
from herramientas import ANIOS_CONFIANZA, AVISO_RESULTADOS, MONTO_INICIAL, REFERENCIA
from metricas import promedio_geometrico

# Parejas del mismo mercado: es obvio que se mueven juntas, no se destacan.
MISMO_MERCADO = [
    {"sp500", "bolsa_usa"},
    {"bolsa_alemania", "bolsa_zona_euro", "bolsa_reino_unido"},
    {"tbill_3m_usa", "bono_tesoro_10a_usa", "bonos_empresas_usa"},
]
# Desde aquí la frase de correlaciones.py dice "cuando una sube, la otra suele bajar". Las
# contrarias más débiles también se muestran, como "se mueven un poco al revés" (27/11/2026).
CORTE_CONTRARIAS = -0.4
# Nombre del Top 1 desde el 26/11/2026 (antes "Gana más, asusta menos"): con el riesgo
# medido por mes, 7 de sus 10 primeros son 🟡, y el nombre viejo los hacía ver como un error.
# Es una relación (ganancia ÷ riesgo); el Top 2 mide la seguridad y el Top 3 la ganancia.
TITULO_TOP1 = "🏆 Top 1 · Mejor relación entre ganancia y riesgo"
# Sin "más fuerte" ni "menos fuerte" (regla del 24/11/2026): se dice "cayó más que la típica".
# Sin "punto" (27/11/2026: es lenguaje técnico).
COLOR_TOP1 = ("El lugar dice qué tan buena fue su relación entre lo que ganó y lo que cayó; el "
              "color dice si cayó más o menos que la inversión típica. Una 🟡 puede tener muy buena relación, pero cayó "
              "más que la típica. Es una herramienta de apoyo, no una recomendación.")
# Lo mismo para el Top 2 (27/11/2026), porque puede confundir que haya
# una 🔴 entre las más seguras (la bolsa de EE. UU. de la OCDE: muy tranquila, pero
# ganó apenas 0.55 % más al año que CETES). El lugar mide la seguridad; el color, si convino.
COLOR_TOP2 = ("El lugar dice qué tan segura fue (qué tan poco subió y bajó y qué tan poco "
              "cayó); el color dice si le convino contra CETES. Una 🔴 puede ser muy tranquila, "
              "pero ganó casi lo mismo que CETES o menos: para eso, conviene más CETES. Es una "
              "herramienta de apoyo, no una recomendación.")
# Ejemplos del Resumen para explicar la volatilidad y el riesgo de pérdida (26/11/2026, M5).
# Se calculan aquí con la tabla mensual, porque esa tabla no se sube a Atlas.
EJEMPLOS_VOLATILIDAD = ["cetes_28", "oro"]
EJEMPLO_RIESGO = "oro"
# Ejemplo del sesgo de supervivencia: empresas actuales de este índice contra su bolsa.
INDICE_EJEMPLO = "S&P/BMV IPC"
BOLSA_EJEMPLO = "bolsa_mexico"
MINIMO_EMPRESAS_EJEMPLO = 5
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
# La primera limitación (sesgo de supervivencia) se arma con números en frase_sesgo().
# {anios} y {meses} se llenan con el periodo (25 años y 300 meses de 2001 a 2025).
LIMITACIONES = [
    "Los índices de la OCDE (bolsas de México, EE.UU., Reino Unido, Alemania, zona euro y "
    "Japón) miden solo el precio, sin dividendos, por eso salen más bajos que el S&P 500 "
    "con dividendos.",
    "La OCDE da el promedio de cada mes y no el precio del último día. Un promedio se mueve "
    "más suave, así que, medido por mes, el riesgo de esas 6 bolsas sale un poco más bajo "
    "de lo que es. Su ganancia al año no cambia.",
    "El rendimiento mensual de los bonos se estima a partir de la tasa de interés que "
    "publica la Reserva Federal (FRED), con la misma fórmula que usa Damodaran para su serie "
    "anual; no es el precio de un bono específico.",
    "El oro se mide desde 2005, porque el fondo GLD (que guarda oro físico) existe desde "
    "noviembre de 2004. Los bienes raíces de EE.UU. ya no se incluyen: la única serie "
    "mensual que hay está suavizada y los haría ver más seguros de lo que fueron.",
    "Cada empresa se mide desde 2001 o desde que empezó a cotizar en la bolsa, si fue "
    "después; las más nuevas tienen menos años (ver el aviso de poca historia).",
    "Las relaciones de los mapas de calor usan a lo más {meses} meses ({anios} años): son "
    "orientativas, y que dos inversiones se muevan juntas no significa que una cause la otra.",
    "No se descuentan comisiones ni impuestos.",
]
ETICA = [
    "Datos de Yahoo Finance usados con fines académicos, con autorización del docente. "
    "No se publican ni se comparten los datos crudos y la base de datos es privada.",
    "Las descargas se hicieron con pocas peticiones (datos mensuales, lotes pequeños y "
    "pausas) para no sobrecargar los sitios.",
    "Fuentes: Banco de México (SIE), Banco Central Europeo (BCE), FRED (Reserva Federal "
    "de St. Louis; la serie BAA es © Moody's), OCDE (CC BY 4.0), Wikipedia (CC BY-SA 4.0), "
    "Yahoo Finance (uso académico) y Damodaran (NYU Stern), este último solo para comprobar.",
    "Los tipos de cambio del euro, la libra y el yen se tomaron del BCE, una fuente "
    "oficial, para depender menos de Yahoo Finance.",
]


def pesos(valor):
    """Formato de dinero: $16,491."""
    return f"${valor:,.0f}"


def pct(valor, signo=False):
    """Formato de porcentaje con un decimal: 2.0 % (con signo opcional)."""
    return f"{valor:+.1f} %" if signo else f"{valor:.1f} %"


def ficha(fila):
    """Resumen de una inversión para el tablero."""
    return {
        "inversion": fila["inversion"],
        "categoria": fila["categoria"],
        "ganancia_anual_real_pct": round(float(fila["ganancia_anual_real_pct"]), 2),
        "volatilidad_pct": round(float(fila["volatilidad_pct"]), 2),
        "riesgo_perdida_pct": round(float(fila["riesgo_perdida_pct"]), 2),
        "valor_final_10000": round(float(fila["valor_final_10000"]), 0),
        "anios_historia": int(fila["anios_historia"]),
        "zona": f"{fila['zona_icono']} {fila['zona_nombre']}",
        "aviso": fila.get("aviso", "") or "",
    }


def mismo_mercado(clave_a, clave_b):
    """True si las dos claves son del mismo mercado (relación obvia)."""
    return any(clave_a in grupo and clave_b in grupo for grupo in MISMO_MERCADO)


def relaciones_destacadas(largo, cantidad=3):
    """Las parejas más relacionadas y las más contrarias, sin las obvias.

    Regresa (juntas, contrarias, nota_contrarias). Las contrarias son las de relación más
    negativa, aunque no lleguen a CORTE_CONTRARIAS: con los datos por mes ninguna llega (la
    más negativa, Bolsa México y Bonos EE.UU. 3 meses, da -0.3996) y la lista salía vacía.
    Por eso (27/11/2026) se muestran las que más se mueven al revés aunque sean débiles; esas
    dicen "se mueven un poco al revés" y nota_contrarias lo explica ("" si no hace falta).
    """
    unicas = largo[largo["clave_a"] < largo["clave_b"]].dropna(subset=["pearson"])
    unicas = unicas[[not mismo_mercado(a, b) for a, b in zip(unicas["clave_a"], unicas["clave_b"])]]
    juntas = unicas.nlargest(cantidad, "pearson")
    contrarias = unicas[unicas["pearson"] < 0].nsmallest(cantidad, "pearson")

    def texto(fila):
        """La frase de una pareja; si su relación es negativa pero débil, "se mueven un poco al revés"."""
        frase_pareja = fila["frase"]
        if CORTE_CONTRARIAS < fila["pearson"] < 0:
            frase_pareja = "se mueven un poco al revés"
        return (f"{fila['inversion_a']} y {fila['inversion_b']}: {frase_pareja} "
                f"(relación de {fila['pearson']:.2f}).")
    debiles = (contrarias["pearson"] > CORTE_CONTRARIAS).any()
    nota = ("Ninguna pareja se mueve muy al revés: estas son las que más se acercan, aunque su "
            "relación es débil." if debiles else "")
    return ([texto(f) for _, f in juntas.iterrows()],
            [texto(f) for _, f in contrarias.iterrows()], nota)


def relaciones_factores(largo, minimo=0.4):
    """Para cada factor, la inversión que más gana y la que más pierde cuando sube.

    Solo se nombra una inversión si su relación es clara (0.4 o más, a favor
    o en contra); si no, se dice que ninguna depende claramente del factor.
    """
    frases = []
    for factor, grupo in largo.dropna(subset=["pearson"]).groupby("factor_nombre", sort=False):
        partes = []
        alto, bajo = grupo.loc[grupo["pearson"].idxmax()], grupo.loc[grupo["pearson"].idxmin()]
        if alto["pearson"] >= minimo:
            partes.append(f"{alto['inversion']} {alto['frase']} ({alto['pearson']:.2f})")
        if bajo["pearson"] <= -minimo:
            partes.append(f"{bajo['inversion']} {bajo['frase']} ({bajo['pearson']:.2f})")
        frases.append(f"{factor}: " + ("; ".join(partes) if partes else
                                       "ninguna inversión depende claramente de este factor") + ".")
    return frases


def nombre_mes(mes):
    """"2022-06" -> "junio de 2022"."""
    anio, numero = mes.split("-")
    return f"{MESES[int(numero) - 1]} de {anio}"


def frase_caidas(fila):
    """Frase de lo más que perdió; si su caída máxima fue en un solo mes, no repite el número."""
    caida, peor = abs(fila["caida_maxima_pct"]), abs(fila["peor_mes_pct"])
    mes = nombre_mes(fila["peor_mes"])
    if abs(caida - peor) < 0.5:
        return f"en su peor mes ({mes}) perdió {pct(peor)}"
    return f"llegó a perder {pct(caida)} y en su peor mes ({mes}) perdió {pct(peor)}"


def ejemplo_sesgo(tabla):
    """Compara el promedio de las empresas que hoy están en el IPC contra la bolsa oficial.

    Cada año se promedia el rendimiento real de las empresas actuales del índice (solo
    los años con al menos MINIMO_EMPRESAS_EJEMPLO empresas) y se acumula. Se compara con
    el índice oficial de la OCDE en los mismos años. Regresa None si no hay ningún año
    con esas empresas y la bolsa (30/11/2026: con una descarga de Yahoo cortada la
    primera vez llegaron solo empresas japonesas y el análisis se detenía aquí).
    """
    empresas = tabla[(tabla["categoria"] == "empresa")
                     & tabla["indice"].fillna("").str.contains(INDICE_EJEMPLO, regex=False)]
    por_anio = empresas.groupby("anio")["rendimiento_real_pct"].agg(["mean", "size"])
    por_anio = por_anio[por_anio["size"] >= MINIMO_EMPRESAS_EJEMPLO]
    bolsa = tabla[tabla["clave"] == BOLSA_EJEMPLO].set_index("anio")
    anios = por_anio.index.intersection(bolsa.index)
    if anios.empty:
        return None
    promedio = por_anio.loc[anios, "mean"]
    oficial = bolsa.loc[anios, "rendimiento_real_pct"]
    return {
        "indice": INDICE_EJEMPLO,
        "bolsa_oficial": bolsa["inversion"].iloc[0],
        "primer_anio": int(anios.min()),
        "ultimo_anio": int(anios.max()),
        "empresas_primer_anio": int(por_anio.loc[anios.min(), "size"]),
        "empresas_ultimo_anio": int(por_anio.loc[anios.max(), "size"]),
        "ganancia_empresas_actuales_pct": round(float(promedio_geometrico(promedio)), 2),
        "valor_empresas_actuales": round(float(MONTO_INICIAL * (1 + promedio / 100).prod()), 0),
        "ganancia_bolsa_oficial_pct": round(float(promedio_geometrico(oficial)), 2),
        "valor_bolsa_oficial": round(float(MONTO_INICIAL * (1 + oficial / 100).prod()), 0),
    }


def frase_sesgo(sesgo):
    """Limitación principal: el sesgo de supervivencia, con el ejemplo del IPC.

    Sin el ejemplo (sesgo None, ver ejemplo_sesgo) la frase termina en "empresas actuales.".
    """
    frase = ("Sesgo de supervivencia: solo se analizaron las empresas que están HOY en los "
             "índices. Las que quebraron o salieron no aparecen, así que las empresas salen "
             "mejor de lo que realmente les fue a los inversionistas. Por eso, para hablar de la "
             "bolsa de un país se usa su índice oficial y no el promedio de sus empresas "
             "actuales")
    if sesgo is None:
        return frase + "."
    return (frase + f": con las empresas que hoy están en el IPC, {pesos(MONTO_INICIAL)} se "
            f"habrían vuelto {pesos(sesgo['valor_empresas_actuales'])} "
            f"({pct(sesgo['ganancia_empresas_actuales_pct'])} al año), pero la bolsa mexicana "
            f"oficial los convirtió en {pesos(sesgo['valor_bolsa_oficial'])} "
            f"({pct(sesgo['ganancia_bolsa_oficial_pct'])} al año).")


def explicacion_riesgo(mensual, metricas):
    """Ejemplos con números reales para explicar el riesgo en el Resumen del tablero.

    Se calculan aquí, con la tabla mensual, porque esa tabla no se sube a Atlas (sale de
    los precios mensuales de Yahoo). Solo se guardan resúmenes:
      - volatilidad: para CETES 28 y el oro, el rango de un mes normal (promedio del mes
        menos y más su desviación de un mes) y en cuántos meses pasó así;
      - riesgo: en cuántos meses perdió el oro y su peor mes;
      - por_meses: una inversión que nunca cerró un año perdiendo, pero sí perdió en
        varios meses (Constellation), para explicar por qué el riesgo se mide por mes.
    """
    por_clave = metricas.set_index("clave")
    volatilidad = []
    for clave in EJEMPLOS_VOLATILIDAD:
        reales = mensual.loc[mensual["clave"] == clave, "rendimiento_real_pct"]
        bajo = reales.mean() - reales.std()  # ddof=1, como en el análisis
        alto = reales.mean() + reales.std()
        volatilidad.append({
            "clave": clave, "inversion": por_clave.loc[clave, "inversion"],
            "volatilidad_pct": round(float(por_clave.loc[clave, "volatilidad_pct"]), 2),
            "bajo_mes_pct": round(float(bajo), 2), "alto_mes_pct": round(float(alto), 2),
            "meses_normales": int(reales.between(bajo, alto).sum()), "meses": int(len(reales)),
        })
    oro = por_clave.loc[EJEMPLO_RIESGO]
    meses_oro = mensual.loc[mensual["clave"] == EJEMPLO_RIESGO, "rendimiento_real_pct"]
    riesgo = {
        "clave": EJEMPLO_RIESGO, "inversion": oro["inversion"],
        "meses_con_perdida": int((meses_oro < 0).sum()), "meses": int(len(meses_oro)),
        "peor_mes_pct": round(float(oro["peor_mes_pct"]), 2),
        "peor_mes": nombre_mes(oro["peor_mes"]),
        "riesgo_perdida_pct": round(float(oro["riesgo_perdida_pct"]), 2),
    }
    # La que nunca perdió un año (y, si hay varias, la que perdió en más meses).
    nunca = metricas[metricas["pct_anios_con_perdida"] == 0].sort_values(
        "pct_meses_con_perdida", ascending=False)
    por_meses = None
    if not nunca.empty:
        ejemplo = nunca.iloc[0]
        meses_ejemplo = mensual.loc[mensual["clave"] == ejemplo["clave"], "rendimiento_real_pct"]
        por_meses = {
            "clave": ejemplo["clave"], "inversion": ejemplo["inversion"],
            "anios": int(ejemplo["anios_historia"]),
            "meses_con_perdida": int((meses_ejemplo < 0).sum()), "meses": int(len(meses_ejemplo)),
            "caida_maxima_pct": round(float(ejemplo["caida_maxima_pct"]), 2),
            "peor_mes_pct": round(float(ejemplo["peor_mes_pct"]), 2),
            "peor_mes": nombre_mes(ejemplo["peor_mes"]),
        }
    return {"volatilidad": volatilidad, "riesgo": riesgo, "por_meses": por_meses}


def respuesta_principal(cetes, mejor_fija, arriba_no_verdes, primera_empresa):
    """Las 3 frases de la respuesta: la referencia (CETES 28), la mejor que no es empresa y la
    mejor empresa.

    mejor_fija: la mejor que no es empresa en la zona 🟢; arriba_no_verdes: las que no son
    empresas y quedaron más arriba en el Top 1 sin ser 🟢 (bitcoin).
    """
    return [
        f"La referencia es CETES a 28 días: ganó {pct(cetes['ganancia_anual_real_pct'])} al "
        f"año ya sin inflación. {pesos(MONTO_INICIAL)} de finales de 2000 se volvieron "
        f"{pesos(cetes['valor_final_10000'])}, ya descontando la inflación.",
        f"Sin contar empresas, la mejor en la zona 🟢 fue "
        f"{mejor_fija['inversion']}: ganó {pct(mejor_fija['ganancia_anual_real_pct'])} al "
        f"año ({pct(mejor_fija['ventaja_vs_cetes_pct'])} más al año que CETES), con un "
        f"riesgo de pérdida de {pct(mejor_fija['riesgo_perdida_pct'])}."
        + ("" if arriba_no_verdes.empty else
           f" {' y '.join(arriba_no_verdes['inversion'])} quedó más arriba en el "
           f"{TITULO_TOP1}, pero en la zona {arriba_no_verdes.iloc[0]['zona_icono']} porque "
           "cayó más que la inversión típica (su peor mes: "
           f"{pct(arriba_no_verdes.iloc[0]['peor_mes_pct'])})."),
        f"La empresa con la mejor relación entre ganancia y riesgo fue "
        f"{primera_empresa['inversion']} ({primera_empresa['anios_historia']} años de "
        f"historia): ganó {pct(primera_empresa['ventaja_vs_cetes_pct'])} más al año que CETES, "
        f"con un riesgo de pérdida de {pct(primera_empresa['riesgo_perdida_pct'])}.",
    ]


def hallazgos(metricas, mapa_b):
    """Los 5 "¿Sabías que...?" del Resumen: los bonos de EE.UU. en pesos, el dólar y la bolsa
    mexicana, bitcoin, las bolsas del mundo y cuántas quedaron en cada color del semáforo."""
    por_clave = metricas.set_index("clave")
    cetes = por_clave.loc[REFERENCIA]
    bono10 = por_clave.loc["bono_tesoro_10a_usa"]
    tbill = por_clave.loc["tbill_3m_usa"]
    bitcoin = por_clave.loc["bitcoin"]
    dolar = mapa_b[mapa_b["factor"] == "variacion_dolar_pct"].set_index("clave")["pearson"]
    # Solo las seis de la OCDE (todas sin dividendos), para compararlas en igualdad.
    ocde = metricas[metricas["clave"].str.startswith("bolsa_")].sort_values(
        "ganancia_anual_real_pct", ascending=False)
    zonas = metricas["zona_nombre"].value_counts()
    return [
        f"En pesos, los bonos del gobierno de EE.UU. no son tan seguros: el de 10 años ganó "
        f"{pct(bono10['ganancia_anual_real_pct'])} al año y llegó a caer "
        f"{pct(abs(bono10['caida_maxima_pct']))}; el de 3 meses dio "
        f"{pct(tbill['ganancia_anual_real_pct'], True)}. Se mueven casi igual que el dólar "
        f"(relación de {dolar['tbill_3m_usa']:.2f}): para un mexicano son más una apuesta "
        "al dólar que una inversión segura.",
        f"Cuando el dólar sube, la bolsa mexicana suele bajar (relación de "
        f"{dolar['bolsa_mexico']:.2f}).",
        f"Bitcoin fue el que más ganó ({pct(bitcoin['ganancia_anual_real_pct'])} al año desde "
        f"{bitcoin['primer_anio']}), pero también el que más asusta: "
        f"{frase_caidas(bitcoin)}.",
        f"De las {len(ocde)} bolsas del mundo medidas con su índice oficial (sin "
        f"dividendos), la que más ganó fue {ocde.iloc[0]['inversion'].split(' (')[0]} "
        f"({pct(ocde.iloc[0]['ganancia_anual_real_pct'])} al año) y la que menos, "
        f"{ocde.iloc[-1]['inversion'].split(' (')[0]} "
        f"({pct(ocde.iloc[-1]['ganancia_anual_real_pct'], True)} al año). En CETES se ganó "
        f"{pct(cetes['ganancia_anual_real_pct'])} al año.",
        f"Semáforo: {zonas.get('La mejor zona', 0)} inversiones en la mejor zona, "
        f"{zonas.get('Gana, pero asusta', 0)} ganan pero asustan, "
        f"{zonas.get('No convino', 0)} no convinieron y "
        f"{zonas.get('Segura pero lenta', 0)} son seguras pero lentas.",
    ]


def armar_conclusiones(tabla, metricas, top1, top2, top3, mapa_a, mapa_b, mensual):
    """Arma el diccionario de conclusiones. No escribe nada: main.py lo guarda en conclusiones.json."""
    # La mejor que no es empresa se busca en la zona verde: bitcoin queda más arriba en
    # el Top 1 (gana muchísimo), pero en amarillo por sus caídas fuertes.
    no_empresas = top1[top1["categoria"] != "empresa"]
    fijas = no_empresas[no_empresas["zona_icono"] == "🟢"]
    arriba_no_verdes = no_empresas[no_empresas["lugar"] < fijas.iloc[0]["lugar"]]
    bolsas = top1[top1["categoria"] == "indice"]
    primera_empresa = top1[top1["categoria"] == "empresa"].iloc[0]
    sesgo = ejemplo_sesgo(tabla)
    con_historia = top3[top3["anios_historia"] >= ANIOS_CONFIANZA]
    segura_no_cetes = top2[~top2["clave"].str.startswith("cetes_")].iloc[0]
    juntas, contrarias, nota_contrarias = relaciones_destacadas(mapa_a)
    cetes = metricas.set_index("clave").loc[REFERENCIA]

    return {
        "pregunta": "¿Qué inversiones de México y del mundo dieron la mayor ganancia con el "
                    "menor riesgo?",
        "respuesta_principal": respuesta_principal(cetes, fijas.iloc[0], arriba_no_verdes,
                                                   primera_empresa),
        "top1": {
            "titulo": "Mejor relación entre ganancia y riesgo",
            "explicacion": "Compara cuánto ganó de más que CETES con qué tan fuerte cae en "
                           "sus meses malos (su riesgo de pérdida): mientras más gana y menos "
                           "cae, más arriba queda. Entran todas las inversiones.",
            "como_leer_color": COLOR_TOP1,
            "primeros": [ficha(f) for _, f in top1.head(3).iterrows()],
            "mejor_bolsa": ficha(bolsas.iloc[0]),
            "mejor_fija": ficha(fijas.iloc[0]),
        },
        "top2": {
            "titulo": "Mayor seguridad",
            "explicacion": "Puntaje de 0 a 100: sube y baja poco, casi nunca pierde, su peor "
                           "mes no es tan malo y no cae mucho. Las que tienen menos de "
                           f"{ANIOS_CONFIANZA} años tienen un puntaje más bajo porque hay menos historia "
                           "para confiar.",
            "como_leer_color": COLOR_TOP2,
            "primeros": [ficha(f) for _, f in top2.head(3).iterrows()],
            "mas_segura_que_no_es_cetes": ficha(segura_no_cetes),
        },
        "top3": {
            "titulo": "Empresas con mayor ganancia",
            "explicacion": "Ganancia anual real de cada empresa, sin importar cuántos años "
                           "tiene. Las de pocos años llevan aviso.",
            "primeros": [ficha(f) for _, f in top3.head(3).iterrows()],
            "mejor_con_10_anios_o_mas": ficha(con_historia.iloc[0]),
        },
        "hallazgos": hallazgos(metricas, mapa_b),
        "mapa_calor": {
            "se_mueven_juntas": juntas,
            "se_mueven_contrarias": contrarias,
            "nota_contrarias": nota_contrarias,
            "factores": relaciones_factores(mapa_b),
            "como_leerlo": "Azul: se mueven juntas. Rojo: cuando una sube, la otra suele "
                           "bajar. Gris: casi no tienen relación. Tener inversiones que no se "
                           "mueven juntas ayuda a que, si una cae, la otra no caiga igual.",
        },
        "sesgo_supervivencia": sesgo,
        "limitaciones": [frase_sesgo(sesgo)]
                        + [t.format(anios=tabla["anio"].nunique(),
                                    meses=tabla["anio"].nunique() * 12) for t in LIMITACIONES],
        "consideraciones_eticas": ETICA,
        "explicacion_riesgo": explicacion_riesgo(mensual, metricas),
        "aviso": AVISO_RESULTADOS,
    }
