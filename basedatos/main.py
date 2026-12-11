"""
PASO 4 DEL PROYECTO: CARGA A MONGODB ATLAS
==========================================
Punto de entrada: sube a MongoDB Atlas los resultados de la limpieza y del
análisis, y comprueba que quedaron completos. No modifica ningún archivo local.

Organización:
  main.py          -> ejecuta la carga en orden y muestra el resumen
  herramientas.py  -> rutas, .env, conexión, lectura de CSV y lista de colecciones
  cargar.py        -> sube cada CSV como colección, los JSON (conclusiones.json y
                      resumen_limpieza.json) y los metadatos
  verificar.py     -> compara Atlas contra los archivos locales

Base de datos: inversiones_u5 (se puede cambiar con MONGODB_BD en el .env).
Colecciones: una por CSV (rendimientos_anuales, empresas, metricas_inversiones,
los tres tops, crecimiento de $10,000, correlaciones, estadísticas,
años de crisis y valores extremos), más "conclusiones" (frases del análisis),
"resumen_limpieza" (calidad de los datos: nulos, duplicados y exclusiones) y
"metadatos".

Qué NO se sube: data/crudo/, los precios mensuales de Yahoo Finance ni la tabla
de rendimientos mensuales (251,772 filas, que salen de esos precios). Solo
rendimientos anuales y resultados (condición de uso académico). Desde el
26/11/2026 (análisis mensual) son 15 colecciones y 47,842 documentos.

El documento "carga" de metadatos se escribe al final, solo si las comprobaciones
salieron bien, con la huella de cada archivo subido (ver cargar.py).

Necesita en el archivo .env (en la carpeta del proyecto):
  MONGODB_URI=mongodb+srv://usuario:contraseña@cluster....mongodb.net/
Si falta, o no hay internet, el programa lo explica y termina sin borrar nada:
los CSV, los Excel y el tablero funcionan igual sin MongoDB.

Antes de correrlo, desde la carpeta del proyecto:
  1. python extraccion/main.py
  2. python Transformacion/limpieza/main.py
  3. python Transformacion/analisis/main.py
  4. python basedatos/main.py
"""
import sys
import time

from cargar import borrar_viejas, cargar_csv, cargar_json, guardar_metadatos
from herramientas import NOMBRE_BD, ProblemaCarga, conectar
from pymongo.errors import PyMongoError
from verificar import verificar


def main():
    """Conecta, sube todo, verifica y devuelve 0 si salió bien (1 si no)."""
    inicio = time.time()
    print("Subiendo resultados a MongoDB Atlas...")
    cliente = None
    try:
        print("\n-> Conexión")
        cliente, bd = conectar()
        print(f"   Conectado a Atlas. Base de datos: {NOMBRE_BD}")

        print("\n-> Carga de colecciones")
        conteos = cargar_csv(bd)
        conteos.update(cargar_json(bd))
        borrar_viejas(bd)

        print("\n-> Comprobaciones")
        problemas = verificar(bd, conteos)
        # Los metadatos van al final y solo si todo cuadró (26/11/2026, fase M4): su
        # documento "carga" con las huellas quiere decir "carga completa y comprobada".
        if not problemas:
            print("\n-> Metadatos de la carga")
            guardar_metadatos(bd, conteos)
    except ProblemaCarga as error:
        print(f"\n   Problema: {error}")
        print("\nNo se subió nada a MongoDB Atlas. Los archivos locales no cambiaron.")
        return 1
    except PyMongoError as error:
        print(f"\n   Atlas respondió con un error: {type(error).__name__}: {error}")
        print("\nLa carga no se completó. Las colecciones que ya existían quedaron como estaban.")
        return 1
    finally:
        if cliente is not None:
            cliente.close()

    total = sum(conteos.values())
    print("\n" + "=" * 62)
    print("RESUMEN DE LA CARGA A MONGODB ATLAS")
    print("=" * 62)
    print(f"  Base de datos: {NOMBRE_BD}")
    print(f"  Colecciones:   {len(conteos) + 1} (incluye metadatos)")
    print(f"  Documentos:    {total:,}")
    print(f"  Tiempo:        {time.time() - inicio:.0f} s")
    if problemas:
        print("\nHubo diferencias entre Atlas y los archivos:")
        for problema in problemas:
            print(f"  - {problema}")
        return 1
    print("\nTodas las comprobaciones salieron bien.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
