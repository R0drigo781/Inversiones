"""
VENTANA: la ventana de carga de Inversiones.exe (tkinter)
=========================================================
Muestra, de arriba a abajo:
  - el título y una línea con lo que se va a hacer ("Primera vez: se descarga todo…");
  - los 5 pasos, cada uno con su ícono: ○ pendiente, un círculo que gira mientras
    trabaja, ✔ verde listo, ✔ gris si no hizo falta, ⚠ ámbar con aviso, ✖ rojo si falló;
    a la derecha, cuánto tardó (o "no hizo falta");
  - la barra de progreso con su porcentaje, el mensaje de lo que está haciendo y el
    tiempo transcurrido;
  - los avisos (recuadro amarillo) y errores (rojo), con los mismos textos que da el
    lanzador (qué página no respondió, por qué, qué se hizo);
  - al final, un recuadro verde "El tablero está listo" y el botón "Abrir tablero";
  - "Ver detalles" (cerrado al abrir): el texto completo que antes
    salía en la ventana negra.

Cómo funciona por dentro: tkinter solo se puede usar desde el hilo principal, así que
el lanzador trabaja en otro hilo y manda todo a una cola (recibir y escribir). La
ventana revisa la cola cada CADA_MS milisegundos y se vuelve a dibujar con lo que
calcula avance.Avance.

Cerrar la ventana cierra el programa (y el tablero), como antes la ventana negra. Si
todavía está trabajando o si el tablero está abierto, primero pregunta.

Se usan símbolos que Tk dibuja bien en Windows (○ ✔ ⚠ ✖ ◐), no emojis de color: Tk 8.6
no los muestra bien.
"""
import ctypes
import queue
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from .avance import PASOS, Avance

TITULO = "Inversiones: mayor ganancia y menor riesgo"  # título de la ventana (las pruebas la buscan así)
# Paleta del proyecto (la misma del tablero)
AZUL = "#2a78d6"
VERDE = "#1baf7a"
AMBAR = "#eda100"
ROJO = "#e34948"
GRIS = "#8a8f98"
TEXTO = "#1f2328"
FONDO = "#ffffff"
FONDO_BARRA = "#e6e9ef"
RECUADROS = {"aviso": ("#fff6e0", AMBAR, "⚠"), "error": ("#fdecec", ROJO, "✖"),
             "listo": ("#e8f7f0", VERDE, "✔")}
ICONOS = {"pendiente": ("○", GRIS), "listo": ("✔", VERDE), "saltado": ("✔", GRIS),
          "aviso": ("⚠", AMBAR), "error": ("✖", ROJO)}
GIRO = "◐◓◑◒"          # el ícono del paso que está trabajando
CADA_MS = 150           # cada cuánto se revisa la cola y se vuelve a dibujar
MAXIMO_RENGLONES = 6    # renglones de un aviso o error; si hay más, se resumen ("… y 3 más")
RENGLONES_DETALLES = 12  # alto de "Ver detalles" (baja si la pantalla es chica)
MARGEN_PANTALLA = 60    # lo que ocupa la barra de tareas de Windows, más un poco
LETRA = "Segoe UI"
CIERRE_SIN_PAUSA_MS = 3000  # con INVERSIONES_SIN_PAUSA, si algo falla, se cierra sola (pruebas)


def preparar_pantalla():
    """Que Windows no dibuje la ventana borrosa en pantallas con escala (125 %, 150 %)."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


class VentanaCarga:
    """La ventana. Se crea en el hilo principal; recibir() y escribir() sirven desde cualquiera."""

    def __init__(self, al_cerrar=None, sin_pausa=False):
        """al_cerrar: función del lanzador que detiene las etapas y el tablero al cerrar.

        Si no hay tkinter o no se puede abrir una ventana, lanza una excepción y el
        lanzador usa la ventana negra de siempre.
        """
        preparar_pantalla()
        self.root = tk.Tk()
        self.al_cerrar = al_cerrar
        self.sin_pausa = sin_pausa
        self.avance = Avance()
        self.cola = queue.Queue()
        # Con escala de pantalla (por ejemplo 150 %), las medidas en píxeles crecen igual.
        self.escala = max(1.0, self.root.winfo_fpixels("1i") / 96)
        self._texto_pendiente = []
        self._recuadros = []          # [(etiqueta, texto que muestra)] de cada aviso o error
        self._detalles_visibles = False
        self._cerrando = False
        self._construir()

    def px(self, medida):
        """Una medida en píxeles, ajustada a la escala de la pantalla."""
        return int(round(medida * self.escala))

    # ------------------------------------------------------------------
    # Lo que llega del lanzador (desde el hilo de trabajo)
    # ------------------------------------------------------------------
    def recibir(self, tipo, datos=None):
        """Una señal del lanzador (ver avance.py), con la hora en que se mandó."""
        self.cola.put(("senal", tipo, (datos or {}, time.monotonic())))

    def escribir(self, texto):
        """Texto que imprimió el lanzador: va a "Ver detalles"."""
        self.cola.put(("texto", texto, None))

    def correr(self, trabajo):
        """Corre trabajo() en otro hilo y la ventana en este. Devuelve 0 si el tablero quedó listo."""
        threading.Thread(target=self._trabajar, args=(trabajo,), daemon=True,
                         name="trabajo").start()
        self._siguiente = self.root.after(CADA_MS, self._revisar)
        self.root.mainloop()
        return 0 if self.avance.terminado else 1

    def _trabajar(self, trabajo):
        """Corre el trabajo del lanzador en el hilo aparte; si truena, lo muestra como error."""
        try:
            trabajo()
        except Exception as error:  # el lanzador ya atrapa sus errores; esto es por si acaso
            self.recibir("error", {"texto": f"Error inesperado: {type(error).__name__}: {error}"})
            self.recibir("fin", {"exito": False})

    # ------------------------------------------------------------------
    # La ventana
    # ------------------------------------------------------------------
    def _construir(self):
        """Arma la ventana: título, los 5 pasos, la barra, el mensaje, la zona de recuadros,
        "Ver detalles" (cerrado) y los botones; al final la centra en la pantalla."""
        raiz = self.root
        raiz.title(TITULO)
        raiz.configure(bg=FONDO)
        raiz.protocol("WM_DELETE_WINDOW", self._cerrar)
        if getattr(sys, "frozen", False):  # el ícono de Inversiones.exe
            try:
                raiz.iconbitmap(default=sys.executable)
            except tk.TclError:
                pass
        estilo = ttk.Style(raiz)
        estilo.theme_use("clam")  # el tema que deja cambiar el color de la barra
        for nombre, color in (("Azul", AZUL), ("Verde", VERDE), ("Rojo", ROJO)):
            estilo.configure(f"{nombre}.Horizontal.TProgressbar", troughcolor=FONDO_BARRA,
                             background=color, bordercolor=FONDO_BARRA, lightcolor=color,
                             darkcolor=color, thickness=self.px(16))

        marco = tk.Frame(raiz, bg=FONDO, padx=self.px(26), pady=self.px(20))
        marco.pack(fill="both", expand=True)
        ancho = self.px(600)
        self.ancho_texto = ancho

        # Los botones van abajo (se acomodan primero para que "Ver detalles" quede arriba de ellos).
        botones = tk.Frame(marco, bg=FONDO)
        botones.pack(side="bottom", fill="x", pady=(self.px(14), 0))
        self.boton_detalles = tk.Button(
            botones, text="▸ Ver detalles", command=self._alternar_detalles, relief="flat", bd=0,
            fg=AZUL, bg=FONDO, activebackground=FONDO, activeforeground=AZUL, font=(LETRA, 10),
            cursor="hand2")
        self.boton_detalles.pack(side="left")
        self.boton_cerrar = tk.Button(
            botones, text="Cerrar", command=self._cerrar, relief="flat", bd=0, bg="#eef0f3",
            fg=TEXTO, activebackground="#e2e5ea", font=(LETRA, 10), padx=self.px(16),
            pady=self.px(5), cursor="hand2")
        self.boton_cerrar.pack(side="right")
        self.boton_tablero = tk.Button(
            botones, text="Abrir tablero", command=self._abrir_tablero, relief="flat", bd=0,
            bg="#b9d1f0", fg="white", activebackground="#1f63b5", activeforeground="white",
            disabledforeground="#f2f6fc", font=(LETRA, 10, "bold"), padx=self.px(16),
            pady=self.px(5), state="disabled")
        self.boton_tablero.pack(side="right", padx=(0, self.px(8)))

        tk.Label(marco, text="Inversiones con mayor ganancia y menor riesgo", font=(LETRA, 15, "bold"),
                 fg=TEXTO, bg=FONDO, anchor="w").pack(fill="x")
        self.subtitulo = tk.Label(marco, text=self.avance.texto_inicio, font=(LETRA, 10), fg=GRIS,
                                  bg=FONDO, anchor="w", justify="left", wraplength=ancho)
        self.subtitulo.pack(fill="x", pady=(self.px(2), self.px(14)))

        pasos = tk.Frame(marco, bg=FONDO)
        pasos.pack(fill="x")
        pasos.columnconfigure(1, weight=1)
        self.filas = {}
        for fila, (numero, nombre) in enumerate(PASOS.items()):
            icono = tk.Label(pasos, text="○", font=(LETRA, 13), fg=GRIS, bg=FONDO, width=2)
            texto = tk.Label(pasos, text=f"{numero}. {nombre}", font=(LETRA, 11), fg=GRIS,
                             bg=FONDO, anchor="w")
            detalle = tk.Label(pasos, text="", font=(LETRA, 10), fg=GRIS, bg=FONDO, anchor="e")
            icono.grid(row=fila, column=0, sticky="w", pady=self.px(2))
            texto.grid(row=fila, column=1, sticky="w", padx=(self.px(6), 0))
            detalle.grid(row=fila, column=2, sticky="e")
            self.filas[numero] = (icono, texto, detalle)

        linea_barra = tk.Frame(marco, bg=FONDO)
        linea_barra.pack(fill="x", pady=(self.px(18), self.px(6)))
        self.barra = ttk.Progressbar(linea_barra, maximum=100, mode="determinate",
                                     style="Azul.Horizontal.TProgressbar")
        self.barra.pack(side="left", fill="x", expand=True)
        self.por_ciento = tk.Label(linea_barra, text="0 %", font=(LETRA, 11, "bold"), fg=TEXTO,
                                   bg=FONDO, width=5, anchor="e")
        self.por_ciento.pack(side="left", padx=(self.px(8), 0))
        self.mensaje = tk.Label(marco, text="", font=(LETRA, 10), fg=TEXTO, bg=FONDO, anchor="w",
                                justify="left", wraplength=ancho)
        self.mensaje.pack(fill="x")
        self.tiempo = tk.Label(marco, text="", font=(LETRA, 9), fg=GRIS, bg=FONDO, anchor="w",
                               justify="left", wraplength=ancho)
        self.tiempo.pack(fill="x", pady=(self.px(2), 0))

        self.zona_recuadros = tk.Frame(marco, bg=FONDO)
        self.zona_recuadros.pack(fill="x", pady=(self.px(10), 0))

        # "Ver detalles": cerrado al abrir (se muestra con el botón).
        self.detalles = ScrolledText(marco, height=RENGLONES_DETALLES, font=("Consolas", 9),
                                     wrap="word", bg="#f7f8fa", fg=TEXTO, relief="flat", bd=0,
                                     state="disabled")

        raiz.minsize(self.px(660), 1)
        self._centrar()
        raiz.lift()
        raiz.focus_force()

    def _centrar(self):
        """Pone la ventana en medio de la pantalla."""
        self.root.update_idletasks()
        ancho, alto = self.root.winfo_reqwidth(), self.root.winfo_reqheight()
        x = max(0, (self.root.winfo_screenwidth() - ancho) // 2)
        y = max(0, (self.root.winfo_screenheight() - alto) // 3)
        self.root.geometry(f"+{x}+{y}")

    def _acomodar(self):
        """Que la ventana quepa en la pantalla cuando crece (un aviso nuevo, "Ver detalles").

        Si ya no cabe donde está, sube; si aun arriba no cabe, "Ver detalles" se hace más
        bajo (tiene su propia barra para desplazarse). Sin esto, en una laptop con pantalla
        chica los botones quedaban fuera de la pantalla.
        """
        self.root.update_idletasks()
        disponible = self.root.winfo_screenheight() - self.px(MARGEN_PANTALLA)
        sobra = self.root.winfo_reqheight() - disponible
        if sobra > 0 and self._detalles_visibles:
            alto_renglon = max(1, self.detalles.winfo_reqheight() // max(1, int(self.detalles.cget("height"))))
            renglones = max(4, int(self.detalles.cget("height")) - sobra // alto_renglon - 1)
            self.detalles.configure(height=renglones)
            self.root.update_idletasks()
        alto = self.root.winfo_reqheight()
        y = self.root.winfo_y()
        if y + alto > disponible:
            self.root.geometry(f"+{self.root.winfo_x()}+{max(0, disponible - alto)}")

    def _recuadro(self, tipo):
        """Un recuadro de color (aviso, error o listo) con una franja a la izquierda."""
        fondo, borde, _ = RECUADROS[tipo]
        caja = tk.Frame(self.zona_recuadros, bg=borde)
        caja.pack(fill="x", pady=(0, self.px(8)))
        interior = tk.Frame(caja, bg=fondo, padx=self.px(12), pady=self.px(8))
        interior.pack(fill="both", expand=True, padx=(self.px(4), 0))
        etiqueta = tk.Label(interior, bg=fondo, fg=TEXTO, font=(LETRA, 10), justify="left",
                            anchor="w", wraplength=self.ancho_texto - self.px(30))
        etiqueta.pack(fill="x")
        return etiqueta

    # ------------------------------------------------------------------
    # Revisar la cola y dibujar
    # ------------------------------------------------------------------
    def _revisar(self):
        """Cada CADA_MS: procesa lo que llegó a la cola, redibuja y se vuelve a programar.

        La cola es la forma segura de pasar datos del hilo de trabajo a tkinter, que solo
        se puede usar desde el hilo de la ventana.
        """
        if self._cerrando:
            return
        try:
            while True:
                clase, valor, datos = self.cola.get_nowait()
                if clase == "texto":
                    self._texto_pendiente.append(valor)
                else:
                    datos, momento = datos
                    self.avance.recibir(valor, datos, momento)
                    if valor in ("tablero_listo", "fin"):
                        self._al_terminar(valor, datos)
        except queue.Empty:
            pass
        if self._texto_pendiente:
            self._agregar_detalles("".join(self._texto_pendiente))
            self._texto_pendiente.clear()
        self._dibujar()
        self._siguiente = self.root.after(CADA_MS, self._revisar)

    def _dibujar(self):
        """Pone en pantalla el estado de Avance: el ícono y el tiempo de cada paso, la barra, el
        porcentaje, el mensaje, el tiempo y los recuadros.

        Un recuadro con más de MAXIMO_RENGLONES renglones se resume: los primeros, cuántos
        faltan y la conclusión (el último renglón).
        """
        avance = self.avance
        self.subtitulo.configure(text=avance.texto_inicio)
        giro = GIRO[int(time.monotonic() * 6) % len(GIRO)]
        for numero, (icono, texto, detalle) in self.filas.items():
            estado = avance.estados[numero]
            if estado == "trabajando":
                icono.configure(text=giro, fg=AZUL)
                texto.configure(fg=TEXTO, font=(LETRA, 11, "bold"))
            else:
                simbolo, color = ICONOS[estado]
                icono.configure(text=simbolo, fg=color)
                texto.configure(fg=GRIS if estado == "pendiente" else TEXTO, font=(LETRA, 11))
            detalle.configure(text=avance.detalles[numero])
        valor = avance.porcentaje()
        self.barra.configure(value=valor)
        self.por_ciento.configure(text=f"{valor} %")
        self.mensaje.configure(text=avance.texto_mensaje())
        self.tiempo.configure(text=avance.texto_tiempo())
        cambio = False
        for indice, aviso in enumerate(avance.mensajes):
            if indice >= len(self._recuadros):
                self._recuadros.append([self._recuadro(aviso["tipo"]), None])
            texto = f"{RECUADROS[aviso['tipo']][2]}  {aviso['texto']}"
            renglones = aviso["detalles"]
            if len(renglones) > MAXIMO_RENGLONES:  # los primeros, cuántos faltan y la conclusión
                renglones = (renglones[:MAXIMO_RENGLONES - 2]
                             + [f"… y {len(renglones) - MAXIMO_RENGLONES + 1} más (en «Ver detalles»)"]
                             + renglones[-1:])
            if renglones:
                texto += "\n" + "\n".join(renglones)
            if aviso["tipo"] == "error":
                texto += "\n\nAbre «Ver detalles» para ver todo lo que pasó."
            if self._recuadros[indice][1] != texto:
                self._recuadros[indice][0].configure(text=texto)
                self._recuadros[indice][1] = texto
                cambio = True
        if cambio:
            self._acomodar()

    def _agregar_detalles(self, texto):
        """Agrega texto al final de "Ver detalles"; baja al final solo si ya se estaba viendo el final."""
        abajo = self.detalles.yview()[1] >= 0.999  # si se estaba leyendo más arriba, no se mueve
        self.detalles.configure(state="normal")
        self.detalles.insert("end", texto)
        self.detalles.configure(state="disabled")
        if abajo:
            self.detalles.see("end")

    def _al_terminar(self, tipo, datos):
        """Al final: con el tablero listo, barra verde, botón «Abrir tablero» y recuadro verde;
        si falló, barra roja (y, en las pruebas, la ventana se cierra sola)."""
        if tipo == "tablero_listo":
            self.barra.configure(style="Verde.Horizontal.TProgressbar")
            self.boton_tablero.configure(state="normal", bg=AZUL, cursor="hand2")
            listo = self._recuadro("listo")
            listo.configure(text="✔  El tablero está listo y se abrió en tu navegador.\n"
                                 "Si no se abrió, presiona «Abrir tablero». Mientras lo uses, deja "
                                 "abierta esta ventana: al cerrarla, el tablero se apaga.")
            self.avance.texto_inicio = "Listo."
            self._acomodar()
        elif not datos.get("exito"):
            self.barra.configure(style="Rojo.Horizontal.TProgressbar")
            if self.sin_pausa:
                self.root.after(CIERRE_SIN_PAUSA_MS, self._salir)

    # ------------------------------------------------------------------
    # Botones
    # ------------------------------------------------------------------
    def _alternar_detalles(self):
        """Botón «Ver detalles»: muestra u oculta el texto completo (empieza oculto)."""
        self._detalles_visibles = not self._detalles_visibles
        if self._detalles_visibles:
            self.detalles.configure(height=RENGLONES_DETALLES)
            self.detalles.pack(fill="both", expand=True, pady=(self.px(10), 0))
            self.boton_detalles.configure(text="▾ Ocultar detalles")
            self.detalles.see("end")
            self._acomodar()
        else:
            self.detalles.pack_forget()
            self.boton_detalles.configure(text="▸ Ver detalles")

    def _abrir_tablero(self):
        """Botón «Abrir tablero»: abre el tablero en el navegador."""
        if self.avance.url:
            webbrowser.open(self.avance.url)

    def _cerrar(self):
        """La X de la ventana o el botón Cerrar: si algo sigue corriendo, primero pregunta."""
        if self.avance.terminado is None:
            pregunta = ("Todavía se está trabajando. Si cierras ahora, se detiene; la próxima vez "
                        "que abras el programa lo vuelve a intentar.\n\n¿Cerrar de todos modos?")
        elif self.avance.terminado:
            pregunta = ("Al cerrar esta ventana se apaga el tablero: dejará de funcionar en el "
                        "navegador.\n\n¿Cerrar?")
        else:
            pregunta = None
        # Con INVERSIONES_SIN_PAUSA (pruebas) no se pregunta: nadie va a contestar.
        if pregunta and not self.sin_pausa and not messagebox.askyesno(
                "Cerrar Inversiones", pregunta, icon="warning", parent=self.root):
            return
        self._salir()

    def _salir(self):
        """Cierra de verdad: cancela la siguiente revisión, cierra las etapas y el tablero
        (al_cerrar) y destruye la ventana. Si al_cerrar falla, la ventana se cierra igual."""
        if self._cerrando:
            return
        self._cerrando = True
        try:  # que no quede programada otra revisión de una ventana que ya no existe
            self.root.after_cancel(self._siguiente)
        except (AttributeError, tk.TclError):
            pass
        if self.al_cerrar:
            try:
                self.al_cerrar()
            except Exception:
                pass
        self.root.destroy()
