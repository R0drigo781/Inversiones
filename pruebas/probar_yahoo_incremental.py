"""
Prueba de la descarga de solo lo pendiente en Yahoo (fase 3 del ejecutable, 25/11/2026).

Qué hace:
  1. Copia data/crudo/ a una carpeta de prueba (%TEMP%\\inversiones_pruebas\\yahoo).
     data/crudo/ del proyecto NO se toca.
  2. En la copia borra todas las filas de 3 empresas (Apple, Grupo Bimbo y
     Toyota) de yahoo_precios_mensuales.csv.
  3. Corre solo extraer_yahoo() apuntando a la copia.
  4. Revisa que:
     - se pidieron exactamente esas 3 empresas (1 lote);
     - regresaron con su historial completo (desde 2000-12 hasta el último mes completo);
     - las otras empresas quedaron idénticas;
     - no se guardó el mes en curso.

No necesita el token de Banxico ni la conexión a Atlas: solo usa Yahoo
(3 empresas, con las mismas reglas de siempre: lotes, sin hilos y pausas).

Uso, desde la carpeta del proyecto:
    .venv\\Scripts\\python pruebas/probar_yahoo_incremental.py
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pandas as pd

PROYECTO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROYECTO / "extraccion"))
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

import apoyo  # noqa: E402
from fuentes.generales import yahoo_precios  # noqa: E402

BORRAR = ["AAPL", "BIMBOA.MX", "7203.T"]


def leer(ruta):
    """Lee un CSV crudo como texto, igual que la extracción."""
    return pd.read_csv(ruta, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def main():
    """Prepara la copia, corre Yahoo y revisa el resultado. Devuelve 0 si todo salió bien."""
    raiz = Path(os.environ.get("TEMP", tempfile.gettempdir())) / "inversiones_pruebas" / "yahoo"
    if raiz.exists():
        shutil.rmtree(raiz)
    shutil.copytree(PROYECTO / "data" / "crudo", raiz / "data" / "crudo")
    print(f"Copia de prueba: {raiz}")

    # La extracción escribe en la copia, no en el proyecto.
    apoyo.CARPETA_PROYECTO = raiz
    apoyo.CARPETA_CRUDO = raiz / "data" / "crudo"
    apoyo.ARCHIVO_REGISTRO = raiz / "data" / "registro_descargas.json"

    ruta = apoyo.ruta_crudo("yahoo_precios_mensuales")
    original = yahoo_precios.sin_mes_en_curso(leer(ruta))
    leer(ruta)[lambda d: ~d["ticker"].isin(BORRAR)].to_csv(ruta, index=False, encoding="utf-8-sig")
    print(f"Se borraron de la copia: {', '.join(BORRAR)}")

    yahoo_precios.extraer_yahoo()

    nuevo = leer(ruta)
    pedidas = apoyo.registro_fuentes["yahoo_precios_mensuales"]["empresas_pedidas"]
    otras_antes = original[~original["ticker"].isin(BORRAR)].reset_index(drop=True)
    otras_ahora = nuevo[~nuevo["ticker"].isin(BORRAR)].reset_index(drop=True)
    regresaron = nuevo[nuevo["ticker"].isin(BORRAR)].groupby("ticker")["fecha"].agg(["min", "max", "count"])
    revisiones = {
        f"Se pidieron solo {len(BORRAR)} empresas": pedidas == len(BORRAR),
        "Las 3 regresaron": set(regresaron.index) == set(BORRAR),
        "Con historial completo (desde 2000-12 o desde que cotizan)":
            (regresaron["min"] <= "2000-12-01").all(),
        f"Hasta el último mes completo ({apoyo.ULTIMO_MES_COMPLETO[:7]})":
            (regresaron["max"] == apoyo.ULTIMO_MES_COMPLETO).all(),
        "Las otras empresas quedaron idénticas": otras_antes.equals(otras_ahora),
        "Sin el mes en curso": (nuevo["fecha"] < apoyo.INICIO_MES_ACTUAL).all(),
    }
    print("\nEmpresas que regresaron:")
    print(regresaron.to_string())
    for ticker in BORRAR:  # mismo precio de octubre que antes (o casi, si Yahoo reajustó)
        antes = original.loc[(original["ticker"] == ticker)
                             & (original["fecha"] == apoyo.ULTIMO_MES_COMPLETO), "precio_ajustado"]
        ahora = nuevo.loc[(nuevo["ticker"] == ticker)
                          & (nuevo["fecha"] == apoyo.ULTIMO_MES_COMPLETO), "precio_ajustado"]
        if len(antes) and len(ahora):
            print(f"   {ticker}: precio de {apoyo.ULTIMO_MES_COMPLETO[:7]} antes "
                  f"{float(antes.iloc[0]):.4f}, ahora {float(ahora.iloc[0]):.4f}")
    print()
    for texto, bien in revisiones.items():
        print(f"{'✅' if bien else '❌'} {texto}")
    todo_bien = all(revisiones.values())
    print("\nTODO OK" if todo_bien else "\nHAY PROBLEMAS")
    return 0 if todo_bien else 1


if __name__ == "__main__":
    sys.exit(main())
