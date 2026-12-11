"""
VENTANA DE CARGA: lo que ve la persona mientras Inversiones.exe trabaja
=======================================================================
Desde el 27/11/2026. Antes el .exe mostraba el avance en una ventana
negra (terminal) con texto; ahora muestra una ventana con una barra de progreso,
los 5 pasos con su ícono y mensajes en palabras sencillas.

Archivos:
  avance.py   -> la lógica: con las señales del lanzador (un paso empieza o termina,
                 un aviso, un renglón de la salida de una etapa...) calcula el estado
                 de cada paso, el porcentaje de la barra y el mensaje. No usa tkinter,
                 así que se prueba sin abrir la ventana.
  ventana.py  -> la ventana (tkinter, que viene con Python): dibuja lo que dice
                 avance.py, los avisos (amarillo) y errores (rojo), "Ver detalles"
                 (el texto de la terminal, cerrado al abrir) y los botones.

Cómo se conecta con lanzador.py:
  - El lanzador crea la ventana (VentanaCarga) y corre sus pasos en un hilo aparte.
  - Cada cosa importante la avisa con lanzador.senal(tipo, ...), que llega a
    VentanaCarga.recibir(); todo lo que imprime llega también a VentanaCarga.escribir()
    (para "Ver detalles"), además de a la bitácora data/ultima_ejecucion.txt.
  - Si la ventana no se puede abrir (por ejemplo, sin tkinter), el lanzador usa la
    ventana negra de siempre. INVERSIONES_SIN_VENTANA=1 la usa a propósito (pruebas).

Prueba: pruebas/probar_ventana_carga.py.
"""
