"""
PROBAR LA VENTANA DE CARGA (ventana_carga/, 27/11/2026)
=======================================================
Dos partes, sin correr las etapas de verdad:

  logica   Avance (avance.py) con señales inventadas y un reloj falso: el porcentaje en
           cada momento (descarga larga y corta), que nunca baje, los pasos que no hicieron
           falta, la cuenta regresiva de un reintento, el conteo de colecciones de Atlas y
           un error de la primera vez.
  ventana  Abre la ventana de verdad (tkinter) con 5 escenas y guarda una captura de cada
           una en la carpeta temporal de Windows (inversiones_pruebas\\ventana_carga\\):
           trabajando (Yahoo, lote 19 de 38), aviso (Damodaran no respondió; subiendo a
           Atlas), listo, error (la primera vez sin internet) y "Ver detalles" abierto.
           Durante las capturas la ventana se pone encima de las demás.

Uso, desde la carpeta del proyecto:
  .venv\\Scripts\\python pruebas/probar_ventana_carga.py [logica|ventana]   (sin nada: las dos)

La prueba completa, con las etapas de verdad, es probar_lanzador.py (el lanzador abre esta
misma ventana).
"""
import queue
import sys
import tempfile
import time
from pathlib import Path

PROYECTO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROYECTO))
from ventana_carga.avance import Avance  # noqa: E402

CARPETA_CAPTURAS = Path(tempfile.gettempdir()) / "inversiones_pruebas" / "ventana_carga"
fallas = []


def revisar(cond, texto):
    """Imprime OK o FALLA y anota las fallas."""
    print(("  OK    " if cond else "  FALLA ") + texto)
    if not cond:
        fallas.append(texto)


class RelojFalso:
    """Un reloj que solo avanza cuando la prueba lo dice."""

    def __init__(self):
        """Empieza en el segundo 1000 (cualquier número sirve)."""
        self.t = 1000.0

    def __call__(self):
        """La hora del reloj falso; la prueba la mueve cambiando t."""
        return self.t


FUENTES_ANTES_DE_YAHOO = ["CETES desde la API de Banxico", "bonos del Tesoro (Damodaran)",
                          "tasas de EE.UU. (FRED)", "dólar e INPC (Banxico)",
                          "empresas de los índices (Wikipedia)",
                          "euro contra peso, libra y yen (API del BCE)",
                          "S&P 500 y oro (Damodaran)", "bonos de empresas (FRED)",
                          "bolsas de la OCDE"]


def descargas(avance, cuantas):
    """Manda a Avance los renglones "-> Descargando …" de las primeras `cuantas` fuentes."""
    for nombre in FUENTES_ANTES_DE_YAHOO[:cuantas]:
        avance.recibir("renglon", {"etapa": "extraccion", "texto": f"-> Descargando {nombre}..."})


def prueba_logica():
    """Revisa Avance con señales inventadas y el reloj falso: el porcentaje en la descarga
    larga y en la corta, que la barra nunca baje, los pasos que no hicieron falta, la cuenta
    regresiva de un reintento, las colecciones de Atlas y un error de la primera vez."""
    print("=== Lógica del avance")
    # 1. Primera vez (descarga larga) de principio a fin
    reloj = RelojFalso()
    a = Avance(reloj)
    a.recibir("inicio", {"larga": True, "texto": "Primera vez"})
    a.recibir("paso", {"numero": 1, "tiempo": "unos 20 minutos"})
    revisar(a.porcentaje() == 0, f"larga: empieza en 0 % ({a.porcentaje()})")
    descargas(a, 9)
    a.recibir("renglon", {"etapa": "extraccion",
                          "texto": "-> Descargando precios mensuales desde Yahoo Finance..."})
    a.recibir("renglon", {"etapa": "extraccion", "texto": "   Lote 19 de 38: 25 con datos, 0 sin datos"})
    # 9 fuentes de 0.2/11 cada una + la mitad de Yahoo (0.8 × 0.5), todo × 0.72
    revisar(a.porcentaje() == 41, f"larga: a la mitad de Yahoo va en 41 % ({a.porcentaje()})")
    revisar("lote 19 de 38" in a.texto_mensaje(), f"larga: el mensaje dice el lote ({a.texto_mensaje()})")
    a.recibir("fin_paso", {"numero": 1, "resultado": "listo"})
    revisar(a.porcentaje() == 72, f"larga: descarga terminada = 72 % ({a.porcentaje()})")
    for numero, etapa, subtitulos in ((2, "limpieza", 14), (3, "analisis", 8)):
        a.recibir("paso", {"numero": numero})
        for i in range(subtitulos):
            a.recibir("renglon", {"etapa": etapa, "texto": f"-> Parte {i}"})
        a.recibir("fin_paso", {"numero": numero, "resultado": "listo"})
    revisar(a.porcentaje() == 77, f"larga: limpieza y análisis terminados = 77 % ({a.porcentaje()})")
    a.recibir("paso", {"numero": 4})
    a.recibir("renglon", {"etapa": "carga", "texto": "-> Carga de colecciones"})
    for nombre in ["rendimientos_anuales", "empresas", "metricas_inversiones"]:
        a.recibir("renglon", {"etapa": "carga", "texto": f"   {nombre:<28} {20981:>7,} documentos"})
    a.recibir("renglon", {"etapa": "carga", "texto": "  Documentos:    47,841"})  # no cuenta
    revisar(a.colecciones == 3, f"carga: cuenta 3 colecciones, no el resumen ({a.colecciones})")
    revisar("3 de 15" in a.texto_mensaje(), f"carga: el mensaje ({a.texto_mensaje()})")
    a.recibir("fin_paso", {"numero": 4, "resultado": "listo"})
    a.recibir("paso", {"numero": 5, "tiempo": "unos segundos"})
    reloj.t += 30
    a.recibir("fin_paso", {"numero": 5, "resultado": "listo"})
    a.recibir("tablero_listo", {"url": "http://localhost:8501"})
    revisar(a.porcentaje() == 100 and a.terminado is True, f"larga: termina en 100 % ({a.porcentaje()})")
    revisar(a.texto_tiempo() == "Tiempo total: 0:30", f"el tiempo se queda quieto ({a.texto_tiempo()})")
    reloj.t += 60
    revisar(a.texto_tiempo() == "Tiempo total: 0:30", "…también un minuto después")

    # 2. Sin nada nuevo (descarga corta, los pasos 2 a 4 no hacen falta)
    a = Avance(RelojFalso())
    a.recibir("inicio", {"larga": False, "texto": "Ya hay datos"})
    a.recibir("paso", {"numero": 1})
    descargas(a, 6)  # la 6.ª está en curso: 5 de 12 terminadas
    revisar(a.porcentaje() == 19, f"corta: 5 de 12 fuentes = 19 % ({a.porcentaje()})")
    a.recibir("fin_paso", {"numero": 1, "resultado": "listo"})
    for numero in (2, 3, 4):
        a.recibir("fin_paso", {"numero": numero, "resultado": "saltado",
                               "detalle": "no hizo falta: no hay datos nuevos"})
    revisar(a.porcentaje() == 95, f"corta: con 2 a 4 saltados = 95 % ({a.porcentaje()})")
    revisar(a.estados[3] == "saltado" and a.detalles[3].startswith("no hizo falta"),
            "corta: el paso 3 dice que no hizo falta")

    # 3. Un reintento: cuenta regresiva y la barra no regresa
    reloj = RelojFalso()
    a = Avance(reloj)
    a.recibir("paso", {"numero": 1})
    descargas(a, 9)
    antes = a.porcentaje()
    a.recibir("reintento", {"etapa": "extraccion", "intento": 1, "total": 3, "espera_s": 60})
    revisar("intento 1 de 3" in a.texto_mensaje() and "1:00" in a.texto_mensaje(),
            f"reintento: cuenta regresiva ({a.texto_mensaje()})")
    reloj.t += 15
    revisar("0:45" in a.texto_mensaje(), f"reintento: 15 s después ({a.texto_mensaje()})")
    descargas(a, 2)  # vuelve a empezar: 1 de 12 terminadas
    revisar(a.porcentaje() == antes, f"reintento: la barra no regresa ({antes} → {a.porcentaje()})")

    # 4. La primera vez sin internet: recuadro rojo con sus renglones
    a = Avance(RelojFalso())
    a.recibir("inicio", {"larga": True, "texto": "Primera vez"})
    a.recibir("paso", {"numero": 1})
    descargas(a, 9)  # recorrió fuentes antes de fallar: la barra subió
    revisar(a.porcentaje() > 0, f"error: mientras descargaba la barra subió ({a.porcentaje()})")
    a.recibir("fin_paso", {"numero": 1, "resultado": "error"})
    a.recibir("error", {"texto": "No se pudieron descargar todos los datos después de 3 intentos."})
    a.recibir("detalle", {"texto": "Estas páginas no respondieron:"})
    a.recibir("detalle", {"texto": "• Banco de México (banxico.org.mx), que trae CETES: no se pudo conectar."})
    a.recibir("fin", {"exito": False})
    revisar(a.terminado is False and a.estados[1] == "error", "error: el paso 1 queda en rojo")
    revisar(len(a.mensajes) == 1 and len(a.mensajes[0]["detalles"]) == 2,
            "error: un recuadro con sus 2 renglones")
    revisar(a.porcentaje() == 0, f"error: al fallar solo cuenta lo que sí terminó: 0 % ({a.porcentaje()})")

    # 5. Una señal que la ventana procesa tarde usa la hora en que se mandó (27/11/2026: la
    #    ventana decía limpieza 0:12 cuando fueron 8 s)
    reloj = RelojFalso()
    a = Avance(reloj)
    a.recibir("paso", {"numero": 2}, momento=reloj.t)
    reloj.t += 12
    a.recibir("fin_paso", {"numero": 2, "resultado": "listo"}, momento=reloj.t - 4)
    revisar(a.detalles[2] == "0:08", f"la duración usa la hora de la señal ({a.detalles[2]})")

    # 6. Un aviso amarillo y una señal desconocida (no truena)
    a = Avance(RelojFalso())
    a.recibir("aviso", {"texto": "Esta página no respondió; se usan sus datos guardados:"})
    a.recibir("detalle", {"texto": "• Damodaran: no se pudo conectar."})
    a.recibir("algo_nuevo", {"x": 1})
    revisar(a.mensajes[0]["tipo"] == "aviso" and a.mensajes[0]["detalles"],
            "aviso: recuadro amarillo con su renglón; una señal desconocida se ignora")


# ----------------------------------------------------------------------
# La ventana de verdad
# ----------------------------------------------------------------------
def guardar_captura(raiz, nombre):
    """Captura de la ventana (solo su contenido), encima de las demás."""
    from PIL import ImageGrab
    raiz.attributes("-topmost", True)
    raiz.update()
    time.sleep(0.3)
    raiz.update()
    x, y = raiz.winfo_rootx(), raiz.winfo_rooty()
    caja = (x, y, x + raiz.winfo_width(), y + raiz.winfo_height())
    CARPETA_CAPTURAS.mkdir(parents=True, exist_ok=True)
    ruta = CARPETA_CAPTURAS / f"{nombre}.png"
    ImageGrab.grab(bbox=caja, all_screens=True).save(ruta)
    print(f"  captura: {ruta}")
    return ruta


def escena(acciones):
    """Abre la ventana y hace las acciones: señales (desde el hilo de trabajo, como el
    lanzador), esperas, capturas y llamadas a la ventana (desde el hilo principal)."""
    from ventana_carga.ventana import VentanaCarga
    ventana = VentanaCarga()
    principal = queue.Queue()  # lo que debe hacerse en el hilo de la ventana

    def trabajo():
        """Hace las acciones en orden, como el hilo del lanzador; al terminar pide cerrar."""
        for accion in acciones:
            if accion[0] == "esperar":
                time.sleep(accion[1])
            elif accion[0] in ("captura", "llamar"):
                principal.put(accion)
                time.sleep(1.2)
            elif accion[0] == "texto":
                ventana.escribir(accion[1])
            else:
                ventana.recibir(accion[0], accion[1])
        principal.put(("cerrar",))

    def revisar_principal():
        """En el hilo de la ventana: hace las capturas y llamadas pendientes. Al cerrar, guarda lo
        que se revisa después (el botón del tablero, la barra, si cabe y los recuadros)."""
        try:
            accion = principal.get_nowait()
        except queue.Empty:
            ventana.root.after(100, revisar_principal)
            return
        if accion[0] == "cerrar":
            # Lo que se revisa después (al cerrar, los botones ya no se pueden leer).
            raiz = ventana.root
            raiz.update_idletasks()
            ventana.foto = {"boton_tablero": str(ventana.boton_tablero.cget("state")),
                            "barra": str(ventana.barra.cget("style")),
                            # que los botones se vean: la ventana termina antes del borde de abajo
                            "cabe": raiz.winfo_rooty() + raiz.winfo_height() <= raiz.winfo_screenheight(),
                            "recuadros": [texto for _, texto in ventana._recuadros]}
            ventana._salir()
            return
        if accion[0] == "captura":
            guardar_captura(ventana.root, accion[1])
        else:
            getattr(ventana, accion[1])()
        ventana.root.after(100, revisar_principal)

    ventana.root.after(400, revisar_principal)
    ventana.correr(trabajo)
    return ventana


def renglones(etapa, textos):
    """Convierte textos en señales "renglon" de esa etapa, como las manda el lanzador."""
    return [("renglon", {"etapa": etapa, "texto": texto}) for texto in textos]


def prueba_ventana():
    """Abre la ventana de verdad en 5 escenas (trabajando, aviso, listo, error y «Ver
    detalles») y revisa lo que muestra; guarda una captura de cada una."""
    print("=== La ventana (tkinter)")
    descargas_antes = [f"-> Descargando {n}..." for n in FUENTES_ANTES_DE_YAHOO]
    trabajando = ([("inicio", {"larga": True, "texto": "Primera vez: se descarga todo de internet. "
                                                       "En total tarda unos 25 minutos."}),
                   ("paso", {"numero": 1, "tiempo": "unos 20 minutos"})]
                  + renglones("extraccion", descargas_antes
                              + ["-> Descargando precios mensuales desde Yahoo Finance...",
                                 "   Lote 19 de 38: 25 con datos, 0 sin datos"])
                  + [("esperar", 0.5), ("captura", "1_trabajando")])
    ventana = escena(trabajando)
    revisar(ventana.avance.porcentaje() == 41, "ventana: trabajando, 41 %")

    aviso = ([("inicio", {"larga": False, "texto": "Ya hay datos descargados: solo se baja lo "
                                                   "nuevo. Última carga a MongoDB Atlas: "
                                                   "25/11/2026 10:15."}),
              ("paso", {"numero": 1, "tiempo": "2 a 3 minutos"})]
             + renglones("extraccion", descargas_antes[:6])
             + [("fin_paso", {"numero": 1, "resultado": "aviso"}),
                ("aviso", {"texto": "Esta página no respondió; se usan sus datos guardados:"}),
                ("detalle", {"texto": "• Damodaran, Universidad de Nueva York "
                                      "(pages.stern.nyu.edu), que trae los datos anuales con los "
                                      "que se comprueban el S&P 500, el oro y los bonos: no se "
                                      "pudo conectar (se usan sus datos del 25/11/2026 19:20)."}),
                ("paso", {"numero": 2, "tiempo": "15 segundos"}),
                ("fin_paso", {"numero": 2, "resultado": "listo"}),
                ("paso", {"numero": 3, "tiempo": "1 minuto"}),
                ("fin_paso", {"numero": 3, "resultado": "listo"}),
                ("paso", {"numero": 4, "tiempo": "3 a 5 minutos"})]
             + renglones("carga", ["-> Carga de colecciones"]
                         + [f"   coleccion_{i:<20} {1000:>7,} documentos" for i in range(8)])
             + [("esperar", 0.5), ("captura", "2_aviso")])
    escena(aviso)

    listo = (aviso[:-1]
             + [("fin_paso", {"numero": 4, "resultado": "listo"}),
                ("paso", {"numero": 5, "tiempo": "unos segundos"}),
                ("fin_paso", {"numero": 5, "resultado": "listo"}),
                ("tablero_listo", {"url": "http://localhost:8501"}),
                ("texto", "INVERSIONES CON MAYOR GANANCIA Y MENOR RIESGO (DESDE 2001)\n"
                          "PASO 1 DE 5: DESCARGAR LOS DATOS DE INTERNET\n"
                          "    -> Descargando CETES desde la API de Banxico...\n"
                          "\n✅ Tablero listo en http://localhost:8501\n"),
                ("esperar", 0.5), ("captura", "3_listo"),
                ("llamar", "_alternar_detalles"), ("captura", "5_detalles")])
    ventana = escena(listo)
    revisar(ventana.avance.terminado is True and ventana.avance.porcentaje() == 100,
            "ventana: listo, 100 %")
    revisar(ventana.foto["boton_tablero"] == "normal", "ventana: «Abrir tablero» se activa")
    revisar(ventana.foto["barra"].startswith("Verde"), "ventana: la barra se pone verde")
    revisar(ventana.foto["cabe"], "ventana: con «Ver detalles» abierto cabe en la pantalla")

    error = [("inicio", {"larga": True, "texto": "Primera vez: se descarga todo de internet. "
                                                 "En total tarda unos 25 minutos."}),
             ("paso", {"numero": 1, "tiempo": "unos 20 minutos"}),
             ("reintento", {"etapa": "extraccion", "intento": 1, "total": 3, "espera_s": 60}),
             ("esperar", 0.3),
             ("fin_paso", {"numero": 1, "resultado": "error"}),
             ("error", {"texto": "No se pudieron descargar todos los datos después de 3 intentos."}),
             ("detalle", {"texto": "Estas páginas no respondieron:"}),
             ("detalle", {"texto": "• Banco de México (banxico.org.mx), que trae CETES, el dólar "
                                   "y la inflación: no se pudo conectar."}),
             ("detalle", {"texto": "• Yahoo Finance (finance.yahoo.com), que trae los precios de "
                                   "las empresas: no hubo conexión con Yahoo."})]
    # Como sin internet de verdad: 7 páginas. El recuadro se resume ("… y N más").
    for pagina in ["Banco Central Europeo (ecb.europa.eu)", "OCDE (oecd.org)",
                   "Wikipedia (wikipedia.org)", "FRED (fred.stlouisfed.org)",
                   "Damodaran (pages.stern.nyu.edu)"]:
        error.append(("detalle", {"texto": f"• {pagina}: no se pudo conectar."}))
    error += [("detalle", {"texto": "Ninguna página respondió: revisa la conexión a internet y "
                                    "vuelve a abrir el programa."}),
              ("llamar", "_alternar_detalles"),
              ("fin", {"exito": False}),
              ("esperar", 0.5), ("captura", "4_error")]
    ventana = escena(error)
    revisar(ventana.avance.terminado is False, "ventana: error, termina sin tablero")
    revisar(ventana.foto["barra"].startswith("Rojo"), "ventana: la barra se pone roja")
    revisar(ventana.foto["boton_tablero"] == "disabled", "ventana: «Abrir tablero» sigue apagado")
    rojo = ventana.foto["recuadros"][0] if ventana.foto["recuadros"] else ""
    # 9 renglones (encabezado, 7 páginas y la conclusión): se ven 4, "… y 4 más" y la conclusión.
    revisar("… y 4 más" in rojo and rojo.rstrip().endswith("todo lo que pasó.")
            and "Ninguna página respondió" in rojo,
            "ventana: un error con 9 renglones se resume y conserva la conclusión")
    revisar(ventana.foto["cabe"], "ventana: el error con «Ver detalles» abierto cabe en la pantalla")


def main():
    """Corre la parte pedida (logica, ventana o, sin nada, las dos). Regresa 0 si todo salió bien."""
    modo = sys.argv[1] if len(sys.argv) > 1 else "todo"
    if modo in ("logica", "todo"):
        prueba_logica()
    if modo in ("ventana", "todo"):
        prueba_ventana()
    print("\nRESULTADO:", "TODO OK" if not fallas else f"{len(fallas)} FALLAS")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
