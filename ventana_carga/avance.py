"""
AVANCE DE LA CARGA: en qué paso va, cómo terminó cada uno y qué porcentaje mostrar
=================================================================================
Lo usa ventana.py. No usa tkinter, así que se puede probar sin abrir la ventana
(pruebas/probar_ventana_carga.py).

El lanzador avisa lo importante con "señales" (lanzador.senal). Avance.recibir(tipo, datos)
las junta en un estado:
  inicio        {larga, texto}            si la descarga será larga (primera vez o mes nuevo
                                          de Yahoo) y el texto de arriba de la ventana
  paso          {numero, tiempo}          empieza un paso (tiempo: "2 a 3 minutos")
  renglon       {etapa, texto}            un renglón que imprimió una etapa (para el avance
                                          dentro del paso y el mensaje de abajo)
  reintento     {etapa, intento, total, espera_s}
  fin_paso      {numero, resultado, detalle}   resultado: listo, saltado, aviso o error
  aviso / error {texto}                   un recuadro amarillo o rojo
  detalle       {texto}                   un renglón más del último aviso o error
  mensaje       {texto}                   el mensaje de abajo
  tablero_listo {url}                     el tablero ya responde
  fin           {exito}                   se terminó sin poder abrir el tablero (exito=False)

Cómo se calcula el porcentaje de la barra:
  - Cada paso pesa según lo que suele tardar (PESOS_LARGA o PESOS_CORTA). Con la descarga
    larga, el paso 1 pesa más: el 25/11/2026 la primera vez tardó 9.5 min de descarga
    (7.8 de Yahoo) contra unos 3 min de Atlas.
  - Un paso que terminó (o que se saltó porque no hacía falta) cuenta completo.
  - Dentro del paso que va:
      1. descarga: cuántas de sus FUENTES ya empezaron ("-> Descargando ...") y, en los
         precios de Yahoo, en qué lote va ("Lote 12 de 38");
      2 y 3. limpieza y análisis: cuántos de sus subtítulos ("-> ...") van;
      4. Atlas: cuántas de sus COLECCIONES ya se subieron;
      5. tablero: el tiempo que lleva contra lo que suele tardar.
    Ninguno pasa de 97 % hasta que el lanzador dice que terminó.
  - La barra nunca regresa: si un paso se reintenta, se queda quieta hasta alcanzarse.
"""
import re
import time

PASOS = {
    1: "Descargar los datos de internet",
    2: "Limpiar los datos",
    3: "Analizar las inversiones",
    4: "Subir los resultados a MongoDB Atlas",
    5: "Abrir el tablero",
}
# Cuánto pesa cada paso en la barra (cada lista suma 1).
PESOS_LARGA = {1: 0.72, 2: 0.02, 3: 0.03, 4: 0.20, 5: 0.03}
PESOS_CORTA = {1: 0.45, 2: 0.04, 3: 0.06, 4: 0.40, 5: 0.05}
# Lo que se cuenta dentro de cada paso (si cambia el código de una etapa, solo se
# mueve un poco distinto la barra: nunca pasa de TOPE_PASO antes de que el paso termine).
FUENTES = 12            # "-> Descargando ..." de extraccion/main.py (procesar_fuente)
PARTE_YAHOO_LARGA = 0.8  # parte de una descarga larga que se va en los precios de Yahoo
SUBTITULOS = {2: 14, 3: 8}  # "-> ..." de la limpieza y del análisis
COLECCIONES = 15        # basedatos: 12 CSV, 2 JSON y metadatos
SEGUNDOS_TABLERO = 15   # lo que suele tardar en responder el tablero
TOPE_PASO = 0.97
TERMINADOS = ("listo", "saltado", "aviso")

# Subtítulos de basedatos/main.py dichos en palabras sencillas.
SUBTITULOS_ATLAS = {
    "Conexión": "Conectando con MongoDB Atlas",
    "Carga de colecciones": "Subiendo los resultados a MongoDB Atlas",
    "Comprobaciones": "Revisando que todo se haya subido bien",
    "Metadatos de la carga": "Guardando los datos de esta carga",
}
VERBOS = {"limpieza": "Limpiando", "analisis": "Analizando"}
LOTE = re.compile(r"Lote (\d+) de (\d+)")
COLECCION = re.compile(r"^\s*\S+\s+[\d,]+ documentos?$")


def reloj_texto(segundos):
    """125 -> '2:05'."""
    segundos = max(0, int(segundos))
    return f"{segundos // 60}:{segundos % 60:02d}"


class Avance:
    """El estado de la carga, armado con las señales del lanzador."""

    def __init__(self, reloj=time.monotonic):
        """Empieza con los 5 pasos pendientes. reloj: de dónde sale la hora (las pruebas usan uno falso)."""
        self.reloj = reloj                      # se cambia en las pruebas
        self._momento = None                    # cuándo se mandó la señal que se procesa
        self.inicio = reloj()
        self.larga = False
        self.texto_inicio = "Preparando…"
        self.estados = {n: "pendiente" for n in PASOS}
        self.detalles = {n: "" for n in PASOS}  # "2:43", "no hizo falta (sin datos nuevos)"
        self.inicio_paso = {}
        self.paso_actual = None
        self.tiempo_paso = None                 # "2 a 3 minutos"
        self.mensaje = "Preparando…"
        self.mensajes = []                      # avisos y errores: {"tipo", "texto", "detalles"}
        self.reintento = None                   # (hasta, intento, total)
        self.maximo = 0.0
        self.terminado = None                   # None: trabajando; True: tablero listo; False: no se pudo
        self.momento_fin = None                 # para que el tiempo se quede quieto al terminar
        self.url = None
        self._reiniciar_conteos()

    def _reiniciar_conteos(self):
        """Pone en cero lo que se cuenta dentro de un paso (fuentes, lotes, subtítulos y colecciones)."""
        self.fuentes = 0          # descargas empezadas en el paso 1
        self.peso_hecho = 0.0     # parte del paso 1 de las fuentes que ya terminaron
        self.en_yahoo = False
        self.lote = None          # (lote, total) de los precios de Yahoo
        self.subtitulos = 0       # "-> ..." de la limpieza o del análisis
        self.colecciones = 0
        self.comprobando = False

    # ------------------------------------------------------------------
    # Señales del lanzador
    # ------------------------------------------------------------------
    def recibir(self, tipo, datos, momento=None):
        """Una señal. momento: cuándo la mandó el lanzador (del mismo reloj).

        Con el momento, los tiempos de cada paso son los reales aunque la ventana procese la
        señal un poco después (por ejemplo, mientras pega mucho texto en "Ver detalles"): sin
        él, el 27/11/2026 la ventana dijo limpieza 0:12 y análisis 0:09 cuando fueron 8 y 15 s.
        """
        metodo = getattr(self, f"_{tipo}", None)
        if metodo is not None:
            self._momento = momento
            try:
                metodo(**datos)
            finally:
                self._momento = None

    def _ahora(self):
        """El momento de la señal que se está procesando o, si no lo trae, el del reloj."""
        return self._momento if getattr(self, "_momento", None) is not None else self.reloj()

    def _inicio(self, larga=False, texto=""):
        """Señal "inicio": si la descarga será larga (cambia lo que pesa cada paso) y el texto de arriba."""
        self.larga = bool(larga)
        self.texto_inicio = texto or self.texto_inicio

    def _paso(self, numero, tiempo=None):
        """Señal "paso": empieza ese paso; guarda la hora y el tiempo aproximado ("2 a 3 minutos")."""
        self.paso_actual = numero
        self.estados[numero] = "trabajando"
        self.inicio_paso[numero] = self._ahora()
        self.tiempo_paso = tiempo
        self.reintento = None
        self._reiniciar_conteos()
        self.mensaje = PASOS[numero] + "…"

    def _fin_paso(self, numero, resultado, detalle=""):
        """Señal "fin_paso": cómo terminó el paso (listo, saltado, aviso o error) y su detalle.

        Si no trae detalle y no se saltó, el detalle es lo que tardó ("2:43").
        """
        self.estados[numero] = resultado
        if not detalle and numero in self.inicio_paso and resultado != "saltado":
            detalle = reloj_texto(self._ahora() - self.inicio_paso[numero])
        self.detalles[numero] = detalle
        if self.paso_actual == numero:
            self.paso_actual = None
            self.tiempo_paso = None
        self.reintento = None

    def _reintento(self, etapa, intento, total, espera_s):
        """Señal "reintento": guarda hasta cuándo se espera (para la cuenta regresiva) y qué intento es."""
        self.reintento = (self._ahora() + espera_s, intento, total)
        self._reiniciar_conteos()

    def _aviso(self, texto):
        """Señal "aviso": un recuadro amarillo nuevo."""
        self.mensajes.append({"tipo": "aviso", "texto": texto, "detalles": []})

    def _error(self, texto):
        """Señal "error": un recuadro rojo nuevo."""
        self.mensajes.append({"tipo": "error", "texto": texto, "detalles": []})

    def _detalle(self, texto):
        """Señal "detalle": un renglón más en el último recuadro (por ejemplo, una página caída)."""
        if self.mensajes:
            self.mensajes[-1]["detalles"].append(texto)

    def _mensaje(self, texto):
        """Señal "mensaje": cambia el texto que dice qué se está haciendo."""
        self.mensaje = texto

    def _tablero_listo(self, url):
        """Señal "tablero_listo": guarda la dirección del tablero y da el trabajo por terminado."""
        self.url = url
        self.terminado = True
        self.momento_fin = self.momento_fin or self._ahora()
        self.mensaje = "El tablero está listo."

    def _fin(self, exito=False):
        """Señal "fin": si no salió bien, marca con error el paso que estaba trabajando y lo dice."""
        if not exito:
            self.terminado = False
            self.momento_fin = self.momento_fin or self._ahora()
            if self.paso_actual is not None:
                self._fin_paso(self.paso_actual, "error")
            self.mensaje = "No se pudo terminar. Lee el recuadro rojo."

    def _renglon(self, etapa, texto):
        """Lo que imprimió una etapa: mueve el avance dentro del paso y cambia el mensaje."""
        limpio = texto.strip()
        subtitulo = limpio[3:].rstrip(".").rstrip("…").strip() if limpio.startswith("-> ") else None
        if etapa == "extraccion":
            if subtitulo and subtitulo.startswith("Descargando"):
                if self.fuentes:  # la fuente anterior ya terminó
                    self.peso_hecho += self._peso_fuente(self.en_yahoo)
                self.fuentes += 1
                self.en_yahoo = subtitulo.startswith("Descargando precios mensuales desde Yahoo")
                self.lote = None
                self.mensaje = f"{subtitulo} ({min(self.fuentes, FUENTES)} de {FUENTES})"
            elif self.en_yahoo and (lote := LOTE.search(limpio)):
                self.lote = (int(lote.group(1)), int(lote.group(2)))
                self.mensaje = (f"Descargando los precios de las empresas (Yahoo Finance): "
                                f"lote {self.lote[0]} de {self.lote[1]}")
        elif etapa in VERBOS and subtitulo:
            self.subtitulos += 1
            self.mensaje = f"{VERBOS[etapa]}: {subtitulo}"
        elif etapa == "carga":
            if subtitulo:
                self.comprobando = subtitulo == "Comprobaciones"
                self.mensaje = SUBTITULOS_ATLAS.get(subtitulo, subtitulo)
            elif COLECCION.match(texto) and not self.comprobando:
                self.colecciones += 1
                self.mensaje = (f"Subiendo los resultados a MongoDB Atlas: "
                                f"{min(self.colecciones, COLECCIONES)} de {COLECCIONES} partes")

    # ------------------------------------------------------------------
    # Lo que muestra la ventana
    # ------------------------------------------------------------------
    def _peso_fuente(self, es_yahoo):
        """Parte del paso 1 que vale una fuente."""
        if not self.larga:
            return 1 / FUENTES
        return PARTE_YAHOO_LARGA if es_yahoo else (1 - PARTE_YAHOO_LARGA) / (FUENTES - 1)

    def parte_del_paso(self, numero):
        """De 0 a TOPE_PASO: cuánto lleva el paso que está trabajando."""
        if numero == 1:
            parte = self.peso_hecho
            if self.en_yahoo and self.lote:
                parte += self._peso_fuente(True) * self.lote[0] / max(self.lote[1], 1)
        elif numero in SUBTITULOS:
            parte = self.subtitulos / SUBTITULOS[numero]
        elif numero == 4:
            parte = 0.05 + 0.85 * self.colecciones / COLECCIONES + (0.07 if self.comprobando else 0)
        else:
            parte = (self.reloj() - self.inicio_paso.get(numero, self.reloj())) / SEGUNDOS_TABLERO
        return max(0.0, min(parte, TOPE_PASO))

    def porcentaje(self):
        """De 0 a 100. Mientras trabaja, nunca baja.

        Si al final no se pudo (terminado False), solo cuentan los pasos que sí terminaron:
        la primera vez sin internet la barra había llegado a 70 % recorriendo las fuentes,
        pero no se logró nada (prueba del 27/11/2026), así que queda en 0 %.
        """
        if self.terminado is True:
            self.maximo = 1.0
        else:
            pesos = PESOS_LARGA if self.larga else PESOS_CORTA
            total = 0.0
            for numero, peso in pesos.items():
                if self.estados[numero] in TERMINADOS:
                    total += peso
                elif self.estados[numero] == "trabajando":
                    total += peso * self.parte_del_paso(numero)
            if self.terminado is False:
                self.maximo = min(total, 0.99)
            else:
                self.maximo = max(self.maximo, min(total, 0.99))
        return round(self.maximo * 100)

    def texto_mensaje(self):
        """El mensaje de abajo; durante un reintento, con la cuenta regresiva."""
        if self.reintento and self.terminado is None:
            hasta, intento, total = self.reintento
            falta = hasta - self.reloj()
            if falta > 0:
                return (f"No salió bien (intento {intento} de {total}). Se vuelve a intentar "
                        f"en {reloj_texto(falta)}…")
        return self.mensaje

    def texto_tiempo(self):
        """'Tiempo transcurrido: 6:12 · Este paso suele tardar 2 a 3 minutos' ('Tiempo total' al final)."""
        if self.momento_fin is not None:
            return f"Tiempo total: {reloj_texto(self.momento_fin - self.inicio)}"
        texto = f"Tiempo transcurrido: {reloj_texto(self.reloj() - self.inicio)}"
        if self.tiempo_paso:
            texto += f"  ·  Este paso suele tardar {self.tiempo_paso}"
        return texto
