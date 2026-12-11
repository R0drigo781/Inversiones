"""
PRUEBAS UNITARIAS DE LAS FUNCIONES DE CÁLCULO (28/11/2026)
==========================================================
Revisa, una por una, las funciones pequeñas que hacen los cálculos del proyecto, con
números que ya se revisaron a mano. No usa internet ni cambia data/: lo que necesita
escribir lo pone en una carpeta temporal. Tarda unos segundos.

Es posible porque las funciones tienen un solo trabajo y casi todas son puras (reciben
datos y regresan un resultado sin cambiar lo que recibieron). Las que se dividieron o
corrigieron en la revisión del 28/11/2026 también se prueban aquí.

Qué revisa:
  extracción  huella() no depende del orden de los renglones; explicar_error();
              marcar_repetidas() no cambia la tabla que recibe; cada SesionContada lleva
              su propia cuenta de peticiones; empresas_sin_ningun_dato() y
              frase_sin_intentar() (30/11/2026: Yahoo cortado a la mitad la primera vez).
  limpieza    tasa efectiva de CETES (10 % a 28 días = 10.63 %); rendimiento_bono() (de
              4.0 % a 4.5 % = −3.62 %) y su fallo temprano con una tasa de 0; juntar_meses()
              (+10 % y −10 % = −1 %); a_pesos_y_real() con Apple 2024 (60.58 % y 54.09 %) sin
              cambiar la tabla; leer_crudo() se detiene si falta una columna.
  análisis    promedio_geometrico() (+100 % y −50 % = 0 %) y su fallo temprano;
              riesgo_de_perdida() (+20, −10, +5 y −20 = 12.91 %); caida_maxima(); zona_de()
              (los 4 colores del semáforo); aviso_historia(); nombre_mes(); leer_limpio() se
              detiene si falta una columna o el archivo viene vacío; ejemplo_sesgo() con
              10 empresas del IPC en 2 años y sin ninguna (None), y frase_sesgo() sin él.
  lanzador    duracion(), fecha_legible(), motivo_corto(), comando_propio(),
              paginas_con_problema() y hubo_internet() con un registro inventado (también
              Yahoo con empresas sin descargar), motivo_descarga_larga() en sus 4 casos,
              anotar_en_memoria() y tablero_responde() sin tablero.
  basedatos   servidores_atlas() con una dirección estándar (sin preguntar a internet) y
              a_documentos() (un año con vacíos sube como entero y el vacío como null).

Las etapas repiten nombres de módulo (herramientas.py, reporte.py, main.py) y por eso el
programa las corre en procesos separados. Aquí se importan una tras otra con importar(),
que antes de cambiar de carpeta quita de la memoria esos nombres.

Uso, desde la carpeta del proyecto:
  .venv\\Scripts\\python pruebas/prueba_unitaria.py
Termina con 0 si todo salió bien y con 1 si algo falló.
"""
import importlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests

PROYECTO = Path(__file__).resolve().parents[1]
COMUNES = ("herramientas", "reporte", "main")  # nombres que se repiten entre etapas
fallas = []
revisadas = 0


def revisar(condicion, texto):
    """Imprime OK o FALLA y anota las fallas."""
    global revisadas
    revisadas += 1
    print(("  OK    " if condicion else "  FALLA ") + texto)
    if not condicion:
        fallas.append(texto)


def cerca(valor, esperado, tolerancia=0.005):
    """True si valor está a lo más a `tolerancia` de lo esperado."""
    return abs(valor - esperado) <= tolerancia


def lanza(error, funcion, *argumentos):
    """Regresa el mensaje si funcion(*argumentos) lanza ese error, o None si no lo lanza."""
    try:
        funcion(*argumentos)
    except error as problema:
        return str(problema) or type(problema).__name__
    return None


def importar(carpeta, *modulos):
    """Importa módulos de una carpeta del proyecto, con los módulos de esa carpeta.

    Antes quita de la memoria los que se llaman igual en otras etapas (COMUNES), para que
    cada etapa use los suyos. Regresa los módulos en el mismo orden.
    """
    for nombre in COMUNES:
        sys.modules.pop(nombre, None)
    ruta = str(PROYECTO / carpeta)
    sys.path.insert(0, ruta)
    try:
        return [importlib.import_module(modulo) for modulo in modulos]
    finally:
        sys.path.remove(ruta)


def prueba_extraccion():
    """Huellas, mensajes de error, empresas repetidas y la cuenta de peticiones a Yahoo."""
    print("\nExtracción")
    apoyo, wikipedia, yahoo = importar("extraccion", "apoyo", "fuentes.apoyo.wikipedia_empresas",
                                       "fuentes.generales.yahoo_precios")
    with tempfile.TemporaryDirectory() as carpeta:
        uno, otro = Path(carpeta) / "uno.csv", Path(carpeta) / "otro.csv"
        uno.write_text("serie,fecha,valor\ncetes_28,02/01/2025,10.0\ncetes_91,02/01/2025,10.2\n",
                       encoding="utf-8")
        otro.write_text("serie,fecha,valor\ncetes_91,02/01/2025,10.2\ncetes_28,02/01/2025,10.0\n",
                        encoding="utf-8")
        revisar(apoyo.huella(uno) == apoyo.huella(otro),
                "huella(): los mismos datos en otro orden dan la misma huella (Banxico cambia el orden)")
        otro.write_text("serie,fecha,valor\ncetes_91,02/01/2025,10.2\ncetes_28,02/01/2025,10.1\n",
                        encoding="utf-8")
        revisar(apoyo.huella(uno) != apoyo.huella(otro), "huella(): un solo dato distinto la cambia")
        revisar(apoyo.huella(Path(carpeta) / "no_existe.csv") is None,
                "huella(): None si el archivo no existe")
    revisar(apoyo.explicar_error(requests.Timeout()) == "El sitio tardó demasiado en responder.",
            "explicar_error(): traduce un Timeout a español")

    empresas = pd.DataFrame({"indice": ["DAX", "EURO STOXX 50", "S&P 500"],
                             "ticker_original": ["SAP", "SAP", "AAPL"],
                             "ticker_yahoo": ["SAP.DE", "SAP.DE", "AAPL"]})
    copia = empresas.copy()
    marcadas = wikipedia.marcar_repetidas(empresas)
    revisar(marcadas["en_varios_indices"].tolist() == [True, True, False]
            and marcadas.loc[0, "otros_indices"] == "EURO STOXX 50",
            "marcar_repetidas(): SAP está en 2 índices y Apple en 1")
    revisar(empresas.equals(copia), "marcar_repetidas(): no cambia la tabla que recibe")

    primera, segunda = (yahoo.SesionContada(impersonate="chrome"),
                        yahoo.SesionContada(impersonate="chrome"))
    primera.peticiones += 3
    revisar(primera.peticiones == 3 and segunda.peticiones == 0 and segunda.errores_conexion == 0,
            "SesionContada: cada sesión lleva su propia cuenta de peticiones")
    primera.close()
    segunda.close()
    vacio = yahoo.a_formato_largo(None, ["AAPL"])
    revisar(vacio.empty and list(vacio.columns) == ["ticker", "fecha", "precio_ajustado", "volumen"],
            "a_formato_largo(): sin datos regresa una tabla vacía con las 4 columnas")

    # Yahoo cortado a la mitad (30/11/2026): Apple tiene precios guardados; Bimbo y Walmart no.
    precios = pd.DataFrame({"ticker": ["1332.T", "AAPL", "AAPL"],
                            "fecha": ["2026-10-01", "2026-09-01", "2026-10-01"]})
    copia = precios.copy()
    faltan = yahoo.empresas_sin_ningun_dato(["AAPL", "WALMEX.MX", "BIMBOA.MX"], precios)
    revisar(faltan == ["BIMBOA.MX", "WALMEX.MX"] and precios.equals(copia),
            "empresas_sin_ningun_dato(): de 3 sin pedir, Apple tiene precios guardados y las "
            "otras 2 no")
    revisar(yahoo.empresas_sin_ningun_dato([], precios) == [],
            "empresas_sin_ningun_dato(): si no quedó ninguna sin pedir, no falta ninguna")
    frases = [yahoo.frase_sin_intentar(836, 836, "no hubo conexión con Yahoo"),
              yahoo.frase_sin_intentar(3, 0, "Yahoo limitó las consultas"),
              yahoo.frase_sin_intentar(4, 1, "no hubo conexión con Yahoo")]
    revisar(frases == ["836 empresas sin descargar porque no hubo conexión con Yahoo",
                       "3 empresas sin actualizar porque Yahoo limitó las consultas",
                       "1 empresa sin descargar y 3 empresas sin actualizar porque no hubo "
                       "conexión con Yahoo"],
            "frase_sin_intentar(): separa las que no tienen ningún precio de las que tienen "
            "guardados")


def prueba_limpieza():
    """CETES, bonos, juntar meses, pesos y sin inflación, y el fallo temprano al leer."""
    print("\nLimpieza")
    herramientas, cetes, fred, unificar = importar(
        "Transformacion/limpieza", "herramientas", "limpiadores.banxico_cetes",
        "limpiadores.fred", "unificar")
    revisar(cerca(cetes.tasa_efectiva(10, 28), 10.63),
            f"tasa_efectiva(): 10 % a 28 días = {cetes.tasa_efectiva(10, 28):.2f} % (esperado 10.63 %)")
    bono = fred.rendimiento_bono(0.04, 0.045) * 100
    revisar(cerca(bono, -3.62), f"rendimiento_bono(): de 4.0 % a 4.5 % = {bono:.2f} % (esperado -3.62 %)")
    varios = fred.rendimiento_bono(pd.Series([0.04, 0.045]), pd.Series([0.045, 0.04])) * 100
    revisar(cerca(varios.iloc[0], -3.62) and varios.iloc[1] > 0,
            "rendimiento_bono(): también con columnas completas (si la tasa baja, el bono gana)")
    mensaje = lanza(ValueError, fred.rendimiento_bono, pd.Series([0.04]), pd.Series([0.0]))
    revisar(mensaje is not None and "mayor que 0" in mensaje,
            "rendimiento_bono(): con una tasa de 0 se detiene y lo dice (fallo temprano)")

    meses = pd.DataFrame({"clave": "prueba", "anio": 2024,
                          "rendimiento_pct": [10.0, -10.0] + [0.0] * 10})
    junto = herramientas.juntar_meses(meses)
    revisar(len(junto) == 1 and cerca(junto.loc[0, "rendimiento_pct"], -1.0, 1e-9)
            and junto.loc[0, "meses"] == 12,
            "juntar_meses(): +10 % y -10 % en un año dan -1 % (1.10 × 0.90 - 1)")

    apple = pd.DataFrame({"rendimiento_original_pct": [30.705], "variacion_moneda_pct": [22.857],
                          "inflacion_pct": [4.21]})
    copia = apple.copy()
    pesos = unificar.a_pesos_y_real(apple)
    revisar(cerca(pesos.loc[0, "rendimiento_pesos_pct"], 60.58, 0.01)
            and cerca(pesos.loc[0, "rendimiento_real_pct"], 54.09, 0.01),
            f"a_pesos_y_real(): Apple 2024 = {pesos.loc[0, 'rendimiento_pesos_pct']:.2f} % en pesos y "
            f"{pesos.loc[0, 'rendimiento_real_pct']:.2f} % sin inflación (esperado 60.58 y 54.09)")
    revisar(apple.equals(copia), "a_pesos_y_real(): no cambia la tabla que recibe")

    # leer_crudo() con una carpeta temporal en lugar de data/crudo/.
    guardadas = herramientas.CARPETA_PROYECTO, herramientas.CARPETA_CRUDO
    with tempfile.TemporaryDirectory() as carpeta:
        herramientas.CARPETA_PROYECTO = Path(carpeta)
        herramientas.CARPETA_CRUDO = Path(carpeta) / "data" / "crudo"
        (herramientas.CARPETA_CRUDO / "apoyo").mkdir(parents=True)
        (herramientas.CARPETA_CRUDO / "apoyo" / "prueba.csv").write_text(
            "serie,fecha\ninpc,01/01/2025\n", encoding="utf-8")
        try:
            mensaje = lanza(herramientas.DatosFaltantes, herramientas.leer_crudo, "prueba",
                            "Prueba", ["serie", "fecha", "valor"])
            revisar(mensaje is not None and "valor" in mensaje,
                    "leer_crudo(): si falta una columna se detiene y dice cuál (fallo temprano)")
        finally:
            herramientas.CARPETA_PROYECTO, herramientas.CARPETA_CRUDO = guardadas


def prueba_analisis():
    """Ganancia, riesgo, caída, semáforo, textos y el fallo temprano al leer."""
    print("\nAnálisis")
    herramientas, metricas, tops, conclusiones = importar(
        "Transformacion/analisis", "herramientas", "metricas", "tops", "conclusiones")
    revisar(cerca(metricas.promedio_geometrico([100, -50]), 0, 1e-9),
            "promedio_geometrico(): +100 % y -50 % dan 0 % (el dinero quedó igual)")
    revisar(lanza(ValueError, metricas.promedio_geometrico, []) is not None
            and lanza(ValueError, metricas.promedio_geometrico, [-150]) is not None,
            "promedio_geometrico(): sin datos o con menos de -100 % se detiene (fallo temprano)")
    riesgo = metricas.riesgo_de_perdida([20, -10, 5, -20])
    revisar(cerca(riesgo, 12.91), f"riesgo_de_perdida(): +20, -10, +5 y -20 = {riesgo:.2f} % "
                                  "(esperado 12.91 %)")
    revisar(np.isnan(metricas.riesgo_de_perdida([5])), "riesgo_de_perdida(): con un solo dato, sin valor")
    revisar(cerca(metricas.caida_maxima([10, -50, 20]), -50, 1e-9),
            "caida_maxima(): sube 10 %, cae 50 % y sube 20 % = caída de -50 %")

    tipico = 17.99
    colores = [tops.zona_de(0.5, 2.5, 1, tipico), tops.zona_de(0.5, 20, 10, tipico),
               tops.zona_de(6.7, 18, 10, tipico), tops.zona_de(36.8, 60, 25, tipico),
               tops.zona_de(3, 4, 1, tipico)]
    revisar(colores == ["gris", "rojo", "verde", "amarillo", "verde"],
            f"zona_de(): los 4 colores del semáforo ({', '.join(colores)})")
    revisar(tops.aviso_historia(3) == "⚠️ poca historia (3 años)" and tops.aviso_historia(25) == "",
            "aviso_historia(): solo las de menos de 10 años llevan aviso")
    revisar(conclusiones.nombre_mes("2022-06") == "junio de 2022",
            "nombre_mes(): 2022-06 -> junio de 2022")

    # Sesgo de supervivencia (30/11/2026). 5 empresas del IPC: +10 % en 2001 y -10 % en 2002
    # ($10,000 x 1.10 x 0.90 = $9,900); la bolsa oficial: +20 % y -20 % ($9,600).
    filas = [{"anio": anio, "clave": f"empresa_{numero}", "inversion": f"Empresa {numero}",
              "categoria": "empresa", "indice": "S&P/BMV IPC", "rendimiento_real_pct": valor}
             for anio, valor in ((2001, 10.0), (2002, -10.0)) for numero in range(5)]
    filas += [{"anio": anio, "clave": "bolsa_mexico", "inversion": "Bolsa Mexicana (OCDE)",
               "categoria": "indice", "indice": None, "rendimiento_real_pct": valor}
              for anio, valor in ((2001, 20.0), (2002, -20.0))]
    tabla = pd.DataFrame(filas)
    sesgo = conclusiones.ejemplo_sesgo(tabla)
    revisar(sesgo["valor_empresas_actuales"] == 9900 and sesgo["valor_bolsa_oficial"] == 9600
            and (sesgo["primer_anio"], sesgo["ultimo_anio"], sesgo["empresas_primer_anio"])
            == (2001, 2002, 5),
            "ejemplo_sesgo(): 5 empresas del IPC dan $9,900 y la bolsa oficial $9,600")
    sin_ipc = tabla.assign(indice=tabla["indice"].where(tabla["clave"] == "bolsa_mexico",
                                                        "Nikkei 225"))
    frase = conclusiones.frase_sesgo(None)
    revisar(conclusiones.ejemplo_sesgo(sin_ipc) is None
            and frase.startswith("Sesgo de supervivencia") and frase.endswith("actuales.")
            and "$" not in frase,
            "ejemplo_sesgo(): sin empresas del IPC da None, y frase_sesgo() se escribe sin el "
            "ejemplo")

    guardadas = herramientas.CARPETA_PROYECTO, herramientas.CARPETA_LIMPIO
    with tempfile.TemporaryDirectory() as carpeta:
        herramientas.CARPETA_PROYECTO = Path(carpeta)
        herramientas.CARPETA_LIMPIO = Path(carpeta)
        (Path(carpeta) / "incompleta.csv").write_text("clave,anio\noro,2025\n", encoding="utf-8")
        (Path(carpeta) / "vacia.csv").write_text("clave,anio\n", encoding="utf-8")
        try:
            falta = lanza(herramientas.DatosFaltantes, herramientas.leer_limpio, "incompleta",
                          ["clave", "anio", "rendimiento_real_pct"])
            vacia = lanza(herramientas.DatosFaltantes, herramientas.leer_limpio, "vacia", ["clave"])
            revisar(falta is not None and "rendimiento_real_pct" in falta
                    and vacia is not None and "vacío" in vacia,
                    "leer_limpio(): se detiene si falta una columna o la tabla está vacía")
        finally:
            herramientas.CARPETA_PROYECTO, herramientas.CARPETA_LIMPIO = guardadas


def prueba_lanzador():
    """Mensajes, comandos, páginas caídas y la memoria del lanzador."""
    print("\nLanzador")
    (lanzador,) = importar(".", "lanzador")
    revisar(lanzador.duracion(45) == "45 s" and lanzador.duracion(192) == "3 min 12 s",
            "duracion(): 45 s y 3 min 12 s")
    revisar(lanzador.fecha_legible("2026-11-25T09:30:00") == "25/11/2026 09:30"
            and lanzador.fecha_legible(None) == "fecha desconocida",
            "fecha_legible(): formato de México y 'fecha desconocida' sin fecha")
    revisar(lanzador.motivo_corto("No se pudo conectar. Revisa tu conexión a internet.")
            == "no se pudo conectar", "motivo_corto(): la primera frase, en minúscula")
    comando = lanzador.comando_propio("--etapa", "limpieza")
    revisar(comando[-2:] == ["--etapa", "limpieza"] and comando[1].endswith("lanzador.py"),
            "comando_propio(): python lanzador.py --etapa limpieza (fuera del .exe)")

    desde = "2026-11-28T09:00:00"
    damodaran = {"revisado": "2026-11-28T09:05:00", "resultado": "sin datos",
                 "pagina": "Damodaran, Universidad de Nueva York",
                 "direccion": "pages.stern.nyu.edu",
                 "problema": "No se pudo conectar. Revisa tu conexión a internet."}
    registro = {"fuentes": {
        "damodaran_bonos_usa": {**damodaran, "contenido": "los bonos de EE. UU."},
        "damodaran_riesgo": {**damodaran, "contenido": "el S&P 500"},
        "banxico_cetes": {"revisado": "2026-11-28T09:01:00", "resultado": "sin cambios"},
        "fred_tasas_seguras": {"revisado": "2026-11-27T10:00:00", "resultado": "sin datos",
                               "pagina": "FRED"},  # de otra descarga: no cuenta
    }}
    renglones = lanzador.paginas_con_problema(registro, desde)
    revisar(len(renglones) == 1 and "pages.stern.nyu.edu" in renglones[0]
            and "los bonos de EE. UU., el S&P 500" in renglones[0]
            and renglones[0].endswith("no se pudo conectar."),
            "paginas_con_problema(): junta las 2 fuentes de Damodaran en un renglón")
    revisar(lanzador.paginas_con_problema(registro, desde, sin_datos=False) == []
            and lanzador.hubo_internet(registro, desde),
            "paginas_con_problema(sin_datos=False) vacío y hubo_internet() (Banxico respondió)")
    registro["fuentes"]["yahoo_precios_mensuales"] = {
        "revisado": "2026-11-28T09:20:00", "resultado": "nuevo", "pagina": "Yahoo Finance",
        "direccion": "finance.yahoo.com", "contenido": "los precios de las empresas",
        "respaldo_parcial": ["836 empresas sin descargar porque no hubo conexión con Yahoo"]}
    renglones = lanzador.paginas_con_problema(registro, desde, sin_datos=False)
    revisar(renglones == ["• Yahoo Finance (finance.yahoo.com), que trae los precios de las "
                          "empresas: 836 empresas sin descargar porque no hubo conexión con "
                          "Yahoo; se pedirán la próxima vez."],
            "paginas_con_problema(): Yahoo cortado a la mitad dice cuántas empresas faltan")

    guardadas = lanzador.CRUDO_YAHOO, lanzador.REGISTRO_DESCARGAS
    with tempfile.TemporaryDirectory() as carpeta:
        lanzador.CRUDO_YAHOO = Path(carpeta) / "yahoo_precios_mensuales.csv"
        lanzador.REGISTRO_DESCARGAS = Path(carpeta) / "registro_descargas.json"
        try:
            motivos = [lanzador.motivo_descarga_larga()]  # sin precios de Yahoo
            lanzador.CRUDO_YAHOO.write_text("ticker,fecha\n", encoding="utf-8")
            mes = lanzador.ultimo_mes_completo()
            for yahoo in ({"mes_completo": "2000-01-01"},
                          {"mes_completo": mes, "empresas_sin_datos": 836},
                          {"mes_completo": mes, "empresas_sin_datos": 0}):
                lanzador.REGISTRO_DESCARGAS.write_text(
                    json.dumps({"fuentes": {"yahoo_precios_mensuales": yahoo}}), encoding="utf-8")
                motivos.append(lanzador.motivo_descarga_larga())
            revisar(motivos == ["primera", "mes_nuevo", "faltantes", None],
                    "motivo_descarga_larga(): primera vez, mes nuevo, empresas que faltaron y "
                    f"nada nuevo ({motivos})")
        finally:
            lanzador.CRUDO_YAHOO, lanzador.REGISTRO_DESCARGAS = guardadas

    guardada = lanzador.ESTADO
    with tempfile.TemporaryDirectory() as carpeta:
        lanzador.ESTADO = Path(carpeta) / "carga_completa.json"
        try:
            lanzador.ESTADO.write_text(json.dumps({"fecha_proceso": "antes", "huellas_atlas": 1}),
                                       encoding="utf-8")
            lanzador.anotar_en_memoria(fecha_carga="hoy")
            lanzador.anotar_en_memoria(fecha_proceso="ahora")
            memoria = json.loads(lanzador.ESTADO.read_text(encoding="utf-8"))
            revisar(memoria == {"fecha_proceso": "ahora", "huellas_atlas": 1, "fecha_carga": "hoy"}
                    and list(memoria) == ["fecha_proceso", "huellas_atlas", "fecha_carga"],
                    "anotar_en_memoria(): cambia solo lo que se le pide y conserva lo demás")
        finally:
            lanzador.ESTADO = guardada
    revisar(lanzador.TerminarAntes(abrir_tablero=True).abrir_tablero is True,
            "TerminarAntes: dice si el tablero puede abrirse con la última carga")
    revisar(lanzador.tablero_responde("http://127.0.0.1:9") is False,
            "tablero_responde(): False si no hay tablero en esa dirección")


def prueba_basedatos():
    """Servidores de una dirección estándar y documentos para MongoDB."""
    print("\nBase de datos")
    (herramientas,) = importar("basedatos", "herramientas")
    servidores = herramientas.servidores_atlas(
        "mongodb://usuario:clave@uno.ejemplo.com:27018,dos.ejemplo.com/base")
    revisar(servidores == ([("uno.ejemplo.com", 27018), ("dos.ejemplo.com", 27017)], True),
            "servidores_atlas(): lee los servidores de una dirección estándar sin internet")
    revisar(herramientas.servidores_atlas("no es una dirección") == ([], False),
            "servidores_atlas(): una dirección que no es de MongoDB da una lista vacía")
    tabla = pd.DataFrame({"anio": [2001.0, np.nan], "valor": [1.5, 2.25], "clave": ["a", "b"]})
    copia = tabla.copy()
    documentos = herramientas.a_documentos(tabla)
    revisar(documentos[0]["anio"] == 2001 and documentos[1]["anio"] is None
            and documentos[1]["valor"] == 2.25,
            "a_documentos(): un año con vacíos sube como 2001 (no 2001.0) y el vacío como null")
    revisar(tabla.equals(copia), "a_documentos(): no cambia la tabla que recibe")


def main():
    """Corre las pruebas de cada parte. Devuelve 0 si todo salió bien y 1 si algo falló."""
    sys.stdout.reconfigure(encoding="utf-8")
    print("PRUEBAS UNITARIAS (funciones de cálculo, sin internet)")
    for prueba in (prueba_extraccion, prueba_limpieza, prueba_analisis, prueba_lanzador,
                   prueba_basedatos):
        prueba()
    print(f"\n{revisadas} revisiones: " + ("TODO OK" if not fallas else f"{len(fallas)} FALLAS"))
    for falla in fallas:
        print(f"  - {falla}")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
