"""
PREPARAR UNA CARPETA DE PRUEBA PARA Inversiones.exe (fase 6, 25/11/2026)
=======================================================================
Copia dist/Inversiones/ (lo que construye construir.bat) a una carpeta de prueba dentro
de %TEMP%\\inversiones_pruebas\\ y, si se pide, le agrega una COPIA de los datos del
proyecto. Los datos del proyecto (data/) nunca se tocan.

Uso, desde la carpeta del proyecto:
  .venv\\Scripts\\python pruebas/preparar_carpeta_exe.py <nombre> [opciones]

  <nombre>             subcarpeta de %TEMP%\\inversiones_pruebas\\ (se borra si ya existe)
  --con-datos          copia data/crudo, data/limpio, data/analisis y los registros
  --sin-memoria        con --con-datos, no copia data/carga_completa.json: el .exe hace
                       como si nunca hubiera subido nada (limpia, analiza y sube a Atlas)
  --quitar-empresas A,B,C   con --con-datos, borra esas empresas de la copia de
                       yahoo_precios_mensuales.csv: el .exe tiene que volver a bajarlas

Después se prueba con:
  .venv\\Scripts\\python pruebas/probar_lanzador.py <carpeta> <carpeta>\\Inversiones.exe
  (con SIN_PYTHON=1 y SIN_TOKENS=1 para simular una PC sin Python)
"""
import argparse
import shutil
import sys
import tempfile
from pathlib import Path

import pandas as pd

PROYECTO = Path(__file__).resolve().parents[1]
DIST = PROYECTO / "dist" / "Inversiones"
BASE = Path(tempfile.gettempdir()) / "inversiones_pruebas"


def main():
    """Prepara la carpeta y escribe su ruta en la última línea. Devuelve 0 si todo salió bien."""
    sys.stdout.reconfigure(encoding="utf-8")
    partes = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    partes.add_argument("nombre")
    partes.add_argument("--con-datos", action="store_true")
    partes.add_argument("--sin-memoria", action="store_true")
    partes.add_argument("--quitar-empresas", default="")
    opciones = partes.parse_args()

    if not (DIST / "Inversiones.exe").exists():
        print(f"No existe {DIST}\\Inversiones.exe: primero corre construir.bat.")
        return 1
    destino = BASE / opciones.nombre
    if BASE not in destino.resolve().parents:  # solo se borra dentro de inversiones_pruebas
        print("El nombre debe ser una subcarpeta simple.")
        return 1
    if destino.exists():
        shutil.rmtree(destino)
    shutil.copytree(DIST, destino)
    print(f"Copiado {DIST.name} -> {destino}")

    if opciones.con_datos:
        data = PROYECTO / "data"
        for carpeta in ("crudo", "limpio", "analisis"):
            shutil.copytree(data / carpeta, destino / "data" / carpeta)
        archivos = ["registro_descargas.json"]
        if not opciones.sin_memoria:
            archivos.append("carga_completa.json")
        for archivo in archivos:
            if (data / archivo).exists():
                shutil.copy2(data / archivo, destino / "data" / archivo)
        print(f"Copia de los datos en {destino / 'data'} "
              f"({'sin' if opciones.sin_memoria else 'con'} carga_completa.json)")
        quitar = [t for t in opciones.quitar_empresas.split(",") if t]
        if quitar:
            ruta = destino / "data" / "crudo" / "generales" / "yahoo_precios_mensuales.csv"
            precios = pd.read_csv(ruta, dtype=str, keep_default_na=False, encoding="utf-8-sig")
            precios[~precios["ticker"].isin(quitar)].to_csv(ruta, index=False, encoding="utf-8-sig")
            print(f"En la copia se borraron: {', '.join(quitar)}")
    print(destino)
    return 0


if __name__ == "__main__":
    sys.exit(main())
