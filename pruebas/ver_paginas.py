"""
VER LAS PÁGINAS DEL TABLERO EN UN NAVEGADOR DE VERDAD (Edge sin ventana)
=======================================================================
Sirve para probar el tablero que ya está corriendo (con el lanzador o con el .exe),
tal como lo vería una persona: abre Edge sin ventana, entra a cada página, espera a
que cargue y lee su texto.

Uso (normalmente lo llama probar_lanzador.py):
  python pruebas/ver_paginas.py http://localhost:8501

Por qué así (24/11/2026): Streamlit dibuja la página con JavaScript y recibe los datos
por websocket. "msedge --dump-dom" y kaleido no ejecutan esa parte, así que solo veían
"You need to enable JavaScript". Aquí se usa el protocolo de depuración de Edge (CDP):
Edge abre con --remote-debugging-port y Python lo controla con la librería websockets
(Python313 y el .venv la traen, porque la usa Streamlit).

Revisa en cada página un texto propio y que no salgan errores. En /tops?top=top2
revisa además que la pestaña abierta sea la del Top 2. Desde el 27/11/2026 revisa también
que la página diga lang="es" y translate="no" (para que el navegador no la traduzca), que
ningún título de tarjeta se corte con "…" y que las tarjetas de un mismo renglón midan lo mismo.

VER_PAGINAS_ESPERAR="<texto>" (fase 5, 25/11/2026): en lugar del texto propio de cada
página, exige ese texto en todas y no revisa la pestaña. Sirve para comprobar que, como
dentro del .exe y sin Atlas, todas muestran "Conectando con la base de datos".

VER_PAGINAS_PERMITIR_LOCAL=1 (26/11/2026): no cuenta como error "Sin conexión a Atlas". Sirve
para el plan B (red que bloquea Atlas): se combina con VER_PAGINAS_ESPERAR="No se pudo
conectar a MongoDB Atlas", el aviso que el tablero pone arriba de cada página.
"""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets

EDGE = next((p for p in [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                         r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]
             if Path(p).exists()), None)
PUERTO_DEPURACION = 9333
PERFIL_EDGE = Path(tempfile.gettempdir()) / "inversiones_pruebas" / "perfil_edge"
PAGINAS = [  # (ruta, texto que debe aparecer)
    ("", "Comparamos"),
    ("ganancia_riesgo", "Cada punto es una inversión"),
    ("tops?top=top2", "Mayor seguridad"),
    ("crecimiento", "Escala para grandes diferencias"),
    ("mapas_calor", "se mueven juntas?"),
    ("buscar", "Grupo Bimbo"),
    ("como_se_hizo", "Apple"),
]
ERRORES = ["Traceback", "ModuleNotFoundError", "FileNotFoundError", "StreamlitAPIException",
           "Error running app", "Sin conexión a Atlas"]
# Tarjetas (st.metric): título cortado (el texto no cabe en su caja) o tarjetas de un mismo
# renglón con distinto alto. Regresa una lista JSON con los problemas (vacía si no hay).
REVISAR_TARJETAS = r"""(() => {
  const problemas = [];
  document.querySelectorAll('[data-testid="stMetricLabel"] [data-testid="stMarkdownContainer"]')
    .forEach(e => { if (e.scrollWidth > e.clientWidth + 1) problemas.push('título cortado: ' + e.innerText); });
  document.querySelectorAll('[data-testid="stHorizontalBlock"]').forEach(renglon => {
    const altos = [...renglon.querySelectorAll(':scope > [data-testid="stColumn"] > [data-testid="stVerticalBlock"]'
      + ' > [data-testid="stElementContainer"]:only-child > [data-testid="stMetric"]')]
      .map(m => Math.round(m.getBoundingClientRect().height)).filter(a => a > 0);
    if (altos.length > 1 && Math.max(...altos) - Math.min(...altos) > 1)
      problemas.push('tarjetas de distinto alto: ' + altos.join('/'));
  });
  return JSON.stringify(problemas);
})()"""
# VER_PAGINAS_PERMITIR_LOCAL=1 (26/11/2026): para probar el plan B (una red que bloquea Atlas),
# donde lo correcto es que el tablero use los datos locales y lo diga.
if os.getenv("VER_PAGINAS_PERMITIR_LOCAL") == "1":
    ERRORES.remove("Sin conexión a Atlas")


async def revisar_paginas(url):
    """Abre Edge, visita cada página y devuelve True si todas salieron bien."""
    PERFIL_EDGE.mkdir(parents=True, exist_ok=True)
    edge = subprocess.Popen([EDGE, "--headless=new", "--disable-gpu",
                             f"--user-data-dir={PERFIL_EDGE}",
                             f"--remote-debugging-port={PUERTO_DEPURACION}",
                             "--window-size=1400,1000", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        pagina = None
        for _ in range(30):  # Edge tarda unos segundos en abrir su puerto de depuración
            try:
                objetivos = json.load(urllib.request.urlopen(
                    f"http://127.0.0.1:{PUERTO_DEPURACION}/json"))
                pagina = next(o for o in objetivos if o["type"] == "page")
                break
            except Exception:
                time.sleep(1)
        if pagina is None:
            print("No se pudo controlar Edge.")
            return False
        async with websockets.connect(pagina["webSocketDebuggerUrl"], max_size=50_000_000) as ws:
            contador = 0

            async def cdp(metodo, **params):
                """Manda una orden a Edge y espera su respuesta."""
                nonlocal contador
                contador += 1
                await ws.send(json.dumps({"id": contador, "method": metodo, "params": params}))
                while True:
                    respuesta = json.loads(await ws.recv())
                    if respuesta.get("id") == contador:
                        return respuesta.get("result", {})

            async def evaluar(js):
                """Corre un JavaScript en la página y regresa su valor ("" si no hay)."""
                respuesta = await cdp("Runtime.evaluate", expression=js, returnByValue=True)
                return respuesta.get("result", {}).get("value", "") or ""

            todo_bien = True
            esperar = os.getenv("VER_PAGINAS_ESPERAR")
            for ruta, marca in PAGINAS:
                marca = esperar or marca
                await cdp("Page.navigate", url=f"{url}/{ruta}")
                inicio = time.time()
                texto = ""
                while time.time() - inicio < 60:
                    await asyncio.sleep(2)
                    texto = await evaluar("document.body.innerText")
                    if marca in texto and "Running" not in texto[-300:]:
                        await asyncio.sleep(3)  # que termine de dibujar
                        texto = await evaluar("document.body.innerText")
                        break
                errores = [e for e in ERRORES if e in texto]
                ok = marca in texto and not errores
                # 27/11/2026: la página debe decir que está en español y que no se traduzca
                # (app.py, SIN_TRADUCIR); con la traducción automática, Streamlit tronaba.
                idioma = await evaluar("document.documentElement.lang + '/' + "
                                       "document.documentElement.getAttribute('translate')")
                if idioma != "es/no":
                    errores.append(f"idioma {idioma} (se esperaba es/no)")
                    ok = False
                # 27/11/2026: ningún título de tarjeta cortado con "…" y las tarjetas de un
                # mismo renglón del mismo alto (estilo.ESTILO_TARJETAS).
                problemas = json.loads(await evaluar(REVISAR_TARJETAS) or "[]")
                if problemas:
                    errores.extend(problemas)
                    ok = False
                extra = ""
                if ruta.startswith("tops") and not esperar:
                    pestana = await evaluar(
                        "[...document.querySelectorAll('[role=tab][aria-selected=true]')]"
                        ".map(e=>e.innerText).join(' | ')")
                    extra = f" pestaña abierta: {pestana}"
                    ok &= "Top 2" in pestana
                if ruta == "":
                    extra = " origen: " + ("Atlas ✅" if "MongoDB Atlas ✅" in texto else "¿?")
                todo_bien &= ok
                print(f"{'OK   ' if ok else 'FALLA'} /{ruta:<16} {time.time() - inicio:4.0f} s, "
                      f"{len(texto):6} caracteres{extra} {errores if errores else ''}")
                if not ok:
                    print("      ", texto[:600].replace("\n", " | "))
            print("RESULTADO:", "TODO OK" if todo_bien else "HAY FALLAS")
            return todo_bien
    finally:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(edge.pid)], capture_output=True)


def main():
    """Revisa las 7 páginas del tablero en la dirección dada.

    Regresa 0 si todas salieron bien, 1 si alguna falló y 2 si falta la dirección o Edge.
    """
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    if EDGE is None:
        print("No se encontró Microsoft Edge.")
        return 2
    return 0 if asyncio.run(revisar_paginas(sys.argv[1].rstrip("/"))) else 1


if __name__ == "__main__":
    sys.exit(main())
