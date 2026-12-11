"""
Pruebas de las fuentes mensuales nuevas (fase M1 del análisis mensual, 26/11/2026).

Revisa qué pasa cuando FRED o Yahoo no responden, y que el S&P 500 con
dividendos y el oro se bajen sin cambiar el formato del archivo. Cada caso
trabaja en una COPIA de data/crudo/ (%TEMP%\\inversiones_pruebas\\m1_<caso>):
data/ del proyecto NO se toca. Al terminar bien, la copia se borra; si algo
falla, se queda para revisarla.

Casos:
  F1  FRED caída la primera vez (la copia no tiene sus CSV): las 2 fuentes de FRED
      quedan "sin datos", el robots.txt se pide una sola vez y el lanzador dice
      "FRED, Reserva Federal de St. Louis (fred.stlouisfed.org) …" y "Las demás
      páginas sí respondieron…" (el BCE sí responde).
  F2  FRED caída, con sus CSV guardados: "respaldo" y el aviso con la fecha.
  Y1  A GLD le falta el último mes y no hay conexión con Yahoo: se conservan sus
      datos, sin esperas, con el aviso "oro (GLD) sin actualizar porque no hubo
      conexión con Yahoo".
  Y2  Lo mismo, con internet: se piden los 2 juntos y el archivo queda idéntico
      (md5) al del proyecto. Sirve si el del proyecto se bajó este mismo mes.
  Y3  Sin yahoo_indices.csv y sin conexión con Yahoo: "sin datos".
  D1  (26/11/2026, fase M2) Damodaran caída la primera vez (la copia no tiene sus CSV).
      Como solo sirve para comprobar, la extracción termina con 0 y avisa, la
      limpieza sigue sin la comparación y su rendimientos_anuales.csv sale idéntico
      (md5) al del proyecto; el lanzador dice "se siguió sin ella". Este caso corre
      la extracción y la limpieza COMPLETAS en la copia (también copia su código), con
      peticiones reales a Banxico, BCE, OCDE, Wikipedia y FRED: ~3 min.

La caída se simula sin cambiar el código: un proxy que no existe (127.0.0.1:9)
y NO_PROXY con las páginas que sí deben responder (requests y curl_cffi
respetan esas variables). No usa Atlas ni el token de Banxico. Peticiones
reales: F1 y F2, el BCE (1); Y2, Yahoo (2 tickers, 1 lote). Tarda ~10 s por caso.

Uso, desde la carpeta del proyecto:
    .venv\\Scripts\\python pruebas/probar_fuentes_mensuales.py          (los 5 casos)
    .venv\\Scripts\\python pruebas/probar_fuentes_mensuales.py F1       (uno solo)
"""
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path

import pandas as pd

PROYECTO = Path(__file__).resolve().parents[1]
CASOS = ["F1", "F2", "Y1", "Y2", "Y3", "D1"]
PROXY_FALSO = "http://127.0.0.1:9"
# Todas responden menos FRED (fred.stlouisfed.org).
TODAS_MENOS_FRED = ("localhost,127.0.0.1,banxico.org.mx,ecb.europa.eu,oecd.org,"
                    "wikipedia.org,yahoo.com,nyu.edu")
NINGUNA = "localhost,127.0.0.1"
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)


def poner_proxy(no_proxy):
    """Manda por el proxy falso todo lo que no esté en no_proxy (esas páginas fallan)."""
    for variable in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy"):
        os.environ[variable] = PROXY_FALSO
    os.environ["NO_PROXY"] = os.environ["no_proxy"] = no_proxy


class Doble(io.TextIOBase):
    """Escribe en pantalla y guarda el texto, para revisarlo al final."""

    def __init__(self):
        """Empieza con el texto guardado vacío."""
        super().__init__()
        self.texto = io.StringIO()

    def write(self, s):
        """Escribe en la pantalla y guarda una copia; regresa cuántos caracteres escribió."""
        sys.__stdout__.write(s)
        self.texto.write(s)
        return len(s)


def correr_d1():
    """Damodaran caída la primera vez: extracción y limpieza completas en una copia. 0 = bien."""
    from dotenv import dotenv_values

    raiz = Path(os.environ.get("TEMP", tempfile.gettempdir())) / "inversiones_pruebas" / "m1_D1"
    if raiz.exists():
        shutil.rmtree(raiz)
    sin_cache = shutil.ignore_patterns("__pycache__")
    shutil.copytree(PROYECTO / "extraccion", raiz / "extraccion", ignore=sin_cache)
    shutil.copytree(PROYECTO / "Transformacion" / "limpieza",
                    raiz / "Transformacion" / "limpieza", ignore=sin_cache)
    shutil.copytree(PROYECTO / "data" / "crudo", raiz / "data" / "crudo")
    shutil.copy2(PROYECTO / "data" / "registro_descargas.json", raiz / "data")
    for archivo in (raiz / "data" / "crudo").glob("*/damodaran_*.csv"):
        archivo.unlink()
    print(f"Copia de prueba (sin los CSV de Damodaran): {raiz}")

    ambiente = dict(os.environ)
    token = dotenv_values(PROYECTO / ".env").get("BANXICO_TOKEN")  # no se imprime
    if token:
        ambiente["BANXICO_TOKEN"] = token
    con_proxy = dict(ambiente)
    for variable in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy"):
        con_proxy[variable] = PROXY_FALSO
    # Todas responden menos Damodaran (pages.stern.nyu.edu).
    con_proxy["NO_PROXY"] = con_proxy["no_proxy"] = (
        "localhost,127.0.0.1,banxico.org.mx,ecb.europa.eu,oecd.org,wikipedia.org,"
        "yahoo.com,stlouisfed.org")

    def correr(programa, env):
        """Corre un main.py con ese ambiente; regresa (código, todo lo que imprimió)."""
        resultado = subprocess.run([sys.executable, str(programa)], env=env, capture_output=True,
                                   text=True, encoding="utf-8", errors="replace")
        return resultado.returncode, resultado.stdout + resultado.stderr

    inicio = time.time()
    desde = datetime.now().isoformat(timespec="seconds")
    codigo_ext, salida_ext = correr(raiz / "extraccion" / "main.py", con_proxy)
    print(salida_ext[-1500:])
    codigo_limp, salida_limp = correr(raiz / "Transformacion" / "limpieza" / "main.py", ambiente)
    print(salida_limp[-1200:])
    segundos = time.time() - inicio

    sys.path.insert(0, str(PROYECTO))
    import json
    import lanzador
    registro = json.loads((raiz / "data" / "registro_descargas.json").read_text(encoding="utf-8"))
    sin_guardados = lanzador.paginas_con_problema(registro, desde, sin_datos=True)
    con_guardados = lanzador.paginas_con_problema(registro, desde, sin_datos=False)
    print("\nLo que diría el lanzador (sin datos guardados):")
    lanzador.mostrar_renglones(sin_guardados)

    def md5(ruta):
        """Huella md5 de un archivo."""
        return hashlib.md5(Path(ruta).read_bytes()).hexdigest()

    fuentes = registro["fuentes"]
    revisiones = {
        "La extracción terminó con 0 (Damodaran solo sirve para comprobar)": codigo_ext == 0,
        "Avisó que se sigue sin Damodaran": "solo sirve para comprobar los resultados" in salida_ext,
        "Las 2 de Damodaran quedaron 'sin datos'": all(
            fuentes[n]["resultado"] == "sin datos" for n in ("damodaran_bonos_usa", "damodaran_riesgo")),
        "Ninguna otra fuente quedó sin datos": sorted(registro["fuentes_sin_datos"]) == [
            "damodaran_bonos_usa", "damodaran_riesgo"],
        "La limpieza terminó con 0": codigo_limp == 0,
        "La limpieza avisó que no comparó contra Damodaran": "No se comparó contra Damodaran" in salida_limp,
        "rendimientos_anuales.csv idéntico (md5) al del proyecto": (
            md5(raiz / "data" / "limpio" / "rendimientos_anuales.csv")
            == md5(PROYECTO / "data" / "limpio" / "rendimientos_anuales.csv")),
        "rendimientos_mensuales.csv idéntico (md5) al del proyecto": (
            md5(raiz / "data" / "limpio" / "rendimientos_mensuales.csv")
            == md5(PROYECTO / "data" / "limpio" / "rendimientos_mensuales.csv")),
        "El lanzador lo pone en 'se siguió sin ella', con su dirección": (
            len(sin_guardados) == 1 and "pages.stern.nyu.edu" in sin_guardados[0]),
        "Y no en 'se usan sus datos guardados'": not any("stern" in r for r in con_guardados),
    }
    print()
    for descripcion, bien in revisiones.items():
        print(f"{'✅' if bien else '❌'} {descripcion}")
    todo_bien = all(revisiones.values())
    print(f"\nD1: {'TODO OK' if todo_bien else 'HAY PROBLEMAS'} ({segundos:.0f} s)")
    if todo_bien:
        shutil.rmtree(raiz, ignore_errors=True)
    return 0 if todo_bien else 1


def correr_caso(caso):
    """Prepara la copia, corre las fuentes del caso y revisa el resultado. 0 = bien."""
    if caso == "D1":
        return correr_d1()
    sys.path.insert(0, str(PROYECTO / "extraccion"))
    sys.path.insert(0, str(PROYECTO))
    import apoyo
    import lanzador
    from fuentes.apoyo.bce_divisas import extraer_bce
    from fuentes.generales.fred_bonos_empresas import extraer_fred_bonos_empresas
    from fuentes.generales.yahoo_indices import extraer_indices
    from fuentes.seguras.usa.fred_tasas import extraer_fred_tasas

    raiz = Path(os.environ.get("TEMP", tempfile.gettempdir())) / "inversiones_pruebas" / f"m1_{caso}"
    if raiz.exists():
        shutil.rmtree(raiz)
    shutil.copytree(PROYECTO / "data" / "crudo", raiz / "data" / "crudo")
    # La extracción escribe en la copia, no en el proyecto.
    apoyo.CARPETA_PROYECTO = raiz
    apoyo.CARPETA_CRUDO = raiz / "data" / "crudo"
    apoyo.ARCHIVO_REGISTRO = raiz / "data" / "registro_descargas.json"
    print(f"Copia de prueba: {raiz}")

    # Cuenta las direcciones pedidas (para ver que el robots.txt de FRED se pide una vez).
    pedidas = []
    pedir_original = apoyo.pedir

    def pedir_contado(metodo, url, *args, **kwargs):
        """Igual que apoyo.pedir, pero anota cada dirección que se pide."""
        pedidas.append(url)
        return pedir_original(metodo, url, *args, **kwargs)

    apoyo.pedir = pedir_contado
    desde = datetime.now().isoformat(timespec="seconds")
    huellas_antes = apoyo.huellas_crudo()
    salida = Doble()
    ruta = apoyo.ruta_crudo("yahoo_indices")
    huella_preparada = None
    inicio = time.time()
    with redirect_stdout(salida):
        if caso in ("F1", "F2"):
            if caso == "F1":
                for archivo in apoyo.CARPETA_CRUDO.glob("*/fred_*.csv"):
                    archivo.unlink()
            poner_proxy(TODAS_MENOS_FRED)
            extraer_bce()  # una página que sí responde (para "las demás sí respondieron")
            extraer_fred_tasas()
            extraer_fred_bonos_empresas()
        else:
            if caso in ("Y1", "Y2"):
                df = pd.read_csv(ruta, dtype=str, keep_default_na=False, encoding="utf-8-sig")
                df = df[~((df["ticker"] == "GLD") & (df["fecha"] == apoyo.ULTIMO_MES_COMPLETO))]
                df.to_csv(ruta, index=False, encoding="utf-8-sig")
                print(f"Se quitó de la copia el mes {apoyo.ULTIMO_MES_COMPLETO[:7]} de GLD.")
            else:
                ruta.unlink()
                print("Se borró yahoo_indices.csv de la copia.")
            huella_preparada = apoyo.huella(ruta)
            if caso in ("Y1", "Y3"):
                poner_proxy(NINGUNA)
            extraer_indices()
        registro = apoyo.guardar_registro(huellas_antes)
        renglones = lanzador.paginas_con_problema(registro, desde)
        print("\nLo que diría el lanzador (paginas_con_problema):")
        lanzador.mostrar_renglones(renglones)
        if caso == "F1":
            print("\nLa primera vez (explicar_primera_descarga_fallida):")
            lanzador.explicar_primera_descarga_fallida(registro, desde)
    segundos = time.time() - inicio
    texto = salida.texto.getvalue()
    fuentes = registro["fuentes"]
    fred = ("fred_tasas_seguras", "fred_bonos_empresas")
    revisiones = {}
    if caso == "F1":
        revisiones["Las 2 de FRED quedaron 'sin datos'"] = all(
            fuentes[n]["resultado"] == "sin datos" for n in fred)
        revisiones["fuentes_sin_datos = las 2 de FRED"] = (
            sorted(registro["fuentes_sin_datos"]) == sorted(fred))
        revisiones["El motivo es 'No se pudo conectar'"] = all(
            "No se pudo conectar" in (fuentes[n]["problema"] or "") for n in fred)
        a_fred = [u for u in pedidas if "stlouisfed" in u]
        revisiones[f"A FRED solo se le pidió el robots.txt, una vez ({len(a_fred)})"] = (
            a_fred == ["https://fred.stlouisfed.org/robots.txt"])
        revisiones["Un solo renglón, el de FRED, con su dirección y lo que trae"] = (
            len(renglones) == 1
            and "FRED, Reserva Federal de St. Louis (fred.stlouisfed.org)" in renglones[0]
            and "bonos del gobierno" in renglones[0] and "bonos de empresas" in renglones[0])
        revisiones["hubo_internet: sí (el BCE respondió)"] = (
            lanzador.hubo_internet(registro, desde) is True)
        revisiones["Dice que las demás sí respondieron"] = "sí respondieron" in texto
    elif caso == "F2":
        revisiones["Las 2 de FRED quedaron 'respaldo'"] = all(
            fuentes[n]["resultado"] == "respaldo" for n in fred)
        revisiones["Ninguna sin datos"] = registro["fuentes_sin_datos"] == []
        revisiones["Los CSV de FRED no cambiaron"] = not [
            a for a in registro["archivos_cambiados"] if "fred" in a]
        revisiones["El aviso dice la fecha de sus datos guardados"] = (
            bool(renglones) and "se usan sus datos del" in renglones[0])
    elif caso == "Y1":
        datos = fuentes["yahoo_indices"]
        revisiones["Resultado 'sin cambios' (se conservó lo guardado)"] = (
            datos["resultado"] == "sin cambios")
        revisiones["El archivo quedó igual a la copia preparada"] = (
            apoyo.huella(ruta) == huella_preparada)
        revisiones["respaldo_parcial avisa solo del oro"] = datos["respaldo_parcial"] == [
            "oro (GLD) sin actualizar porque no hubo conexión con Yahoo"]
        revisiones["Está en fuentes_con_respaldo"] = (
            "yahoo_indices" in registro["fuentes_con_respaldo"])
        revisiones["El lanzador lo menciona en el renglón de Yahoo"] = any(
            "Yahoo Finance" in r and "oro (GLD) sin actualizar" in r for r in renglones)
        revisiones[f"Sin esperas de reintento ({segundos:.0f} s, con la pausa de 5-10 s)"] = (
            segundos < 30)
    elif caso == "Y2":
        datos = fuentes["yahoo_indices"]
        del_proyecto = PROYECTO / "data" / "crudo" / "generales" / "yahoo_indices.csv"
        revisiones["Solo a GLD le faltaba el mes y se pidieron los 2 juntos"] = (
            f"Les falta {apoyo.ULTIMO_MES_COMPLETO[:7]}: GLD. Se piden los 2 juntos" in texto)
        revisiones["Resultado 'nuevo' en la copia"] = datos["resultado"] == "nuevo"
        revisiones["Sin aviso"] = datos["respaldo_parcial"] == []
        revisiones["El archivo quedó idéntico (md5) al del proyecto"] = (
            hashlib.md5(ruta.read_bytes()).hexdigest()
            == hashlib.md5(del_proyecto.read_bytes()).hexdigest())
    elif caso == "Y3":
        datos = fuentes["yahoo_indices"]
        revisiones["Resultado 'sin datos'"] = datos["resultado"] == "sin datos"
        revisiones["Motivo: no hubo conexión con Yahoo"] = (
            (datos["problema"] or "").startswith("No hubo conexión con Yahoo"))
        revisiones["Está en fuentes_sin_datos"] = registro["fuentes_sin_datos"] == ["yahoo_indices"]

    print()
    for descripcion, bien in revisiones.items():
        print(f"{'✅' if bien else '❌'} {descripcion}")
    todo_bien = all(revisiones.values())
    print(f"\n{caso}: {'TODO OK' if todo_bien else 'HAY PROBLEMAS'} ({segundos:.0f} s)")
    if todo_bien:  # si algo falló, la copia se queda para revisarla
        shutil.rmtree(raiz, ignore_errors=True)
    return 0 if todo_bien else 1


def main():
    """Un caso (argumento) o los 5, cada uno en su propio proceso. Devuelve 0 si todos salieron bien."""
    if len(sys.argv) > 1:
        caso = sys.argv[1].upper()
        if caso not in CASOS:
            print(f"Caso desconocido: {caso}. Usa uno de {', '.join(CASOS)}.")
            return 2
        return correr_caso(caso)
    # Cada caso en otro proceso: las fuentes recuerdan cosas entre llamadas (el
    # robots.txt de FRED, el registro) y los proxies falsos no deben pasar al siguiente.
    resultados = {}
    for caso in CASOS:
        print(f"\n{'=' * 20} {caso} {'=' * 20}")
        resultados[caso] = subprocess.run([sys.executable, __file__, caso]).returncode
    print("\nRESUMEN: " + ", ".join(f"{c} {'OK' if r == 0 else 'FALLÓ'}"
                                    for c, r in resultados.items()))
    return 0 if all(r == 0 for r in resultados.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
