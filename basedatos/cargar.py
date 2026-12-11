"""
Sube a MongoDB Atlas los CSV de resultados y los JSON (conclusiones.json del
análisis y resumen_limpieza.json de la limpieza), más un documento de metadatos.

Cómo se reemplaza una colección sin perder datos si algo falla:
  1. Se llena una colección temporal (por ejemplo, "_tmp_metricas_inversiones").
  2. Se crean sus índices (los únicos rechazan filas repetidas).
  3. Solo si todo salió bien, se renombra encima de la colección real.
Si la carga se corta a la mitad (sin internet, por ejemplo), la colección real
queda como estaba y la temporal se borra en el siguiente intento.
Por eso el programa se puede correr las veces que se quiera sin duplicar nada.

El documento "carga" de metadatos se escribe AL FINAL, solo si las comprobaciones
salieron bien (desde el 26/11/2026, fase M4). Lleva la huella md5 de cada archivo
subido (huellas_resultados): con ella el lanzador sabe si Atlas tiene ESTOS
resultados o los de otra versión u otra computadora (por ejemplo, la versión anual).
"""
import hashlib
import json
from datetime import datetime, timezone

from pymongo import ASCENDING

from herramientas import (AVISOS, CARPETA_PROYECTO, CITA, COLECCIONES, COLECCIONES_VIEJAS,
                          DOCUMENTOS_JSON, TAMANO_LOTE, ProblemaCarga, a_documentos,
                          leer_csv)

PREFIJO_TEMPORAL = "_tmp_"


def reemplazar_coleccion(bd, nombre, documentos, indices):
    """Reemplaza por completo una colección con los documentos dados."""
    temporal = bd[PREFIJO_TEMPORAL + nombre]
    temporal.drop()  # restos de un intento anterior que se cortó
    for inicio in range(0, len(documentos), TAMANO_LOTE):
        # ordered=False: Atlas inserta el lote completo aunque llegue desordenado.
        temporal.insert_many(documentos[inicio:inicio + TAMANO_LOTE], ordered=False)
    for campos, unico in indices:
        temporal.create_index([(c, ASCENDING) for c in campos], unique=unico)
    temporal.rename(nombre, dropTarget=True)  # cambia la vieja por la nueva de un golpe


def borrar_viejas(bd):
    """Borra de esta base las colecciones de COLECCIONES_VIEJAS, si todavía existen.

    Solo toca la base del proyecto (bd); las demás bases del clúster no se tocan.
    Devuelve la lista de las que se borraron.
    """
    existentes = set(bd.list_collection_names())
    borradas = [nombre for nombre in COLECCIONES_VIEJAS if nombre in existentes]
    for nombre in borradas:
        bd[nombre].drop()
        print(f"   {nombre:<28} borrada (ya no se usa)")
    return borradas


def cargar_csv(bd):
    """Sube cada CSV de COLECCIONES. Devuelve {colección: documentos subidos}."""
    conteos = {}
    for info in COLECCIONES:
        tabla = leer_csv(info["archivo"])
        documentos = a_documentos(tabla)
        if not documentos:
            raise ProblemaCarga(f"{info['archivo'].name} está vacío.")
        reemplazar_coleccion(bd, info["nombre"], documentos, info["indices"])
        conteos[info["nombre"]] = len(documentos)
        print(f"   {info['nombre']:<28} {len(documentos):>7,} documentos")
    return conteos


def leer_json(ruta, etapa):
    """Lee un JSON de resultados. Lanza ProblemaCarga si no existe."""
    if not ruta.exists():
        raise ProblemaCarga(f"No existe {ruta.relative_to(CARPETA_PROYECTO)}. "
                            f"Corre primero {etapa}.")
    with open(ruta, encoding="utf-8") as archivo:
        return json.load(archivo)


def cargar_json(bd):
    """Sube cada JSON de DOCUMENTOS_JSON como un solo documento (con _id = su colección).

    Devuelve {colección: 1}.
    """
    conteos = {}
    for nombre, ruta, etapa in DOCUMENTOS_JSON:
        documento = leer_json(ruta, etapa)
        documento["_id"] = nombre
        reemplazar_coleccion(bd, nombre, [documento], [])
        conteos[nombre] = 1
        print(f"   {nombre:<28} {1:>7,} documento")
    return conteos


def periodo_de_los_datos():
    """Periodo analizado, como lo escribió la limpieza en resumen_limpieza.json ("2001-2025").

    Desde el 25/11/2026 ya no está escrito a mano: cambia solo cuando entra un
    año completo nuevo.
    """
    ruta, etapa = next((r, e) for n, r, e in DOCUMENTOS_JSON if n == "resumen_limpieza")
    return leer_json(ruta, etapa)["periodo"]


def huellas_resultados():
    """Huella md5 de cada archivo que se sube, sin resumen_limpieza.json.

    Es la misma cuenta que lanzador.huellas_resultados(): la llave es la ruta dentro
    de data/ ("limpio/rendimientos_anuales.csv") y el valor, el md5 del archivo
    completo. resumen_limpieza.json no cuenta porque sus "filas leídas" crecen cada
    semana aunque los resultados no cambien (igual que en el lanzador).
    """
    data = CARPETA_PROYECTO / "data"
    archivos = ([info["archivo"] for info in COLECCIONES]
                + [ruta for nombre, ruta, _ in DOCUMENTOS_JSON if nombre != "resumen_limpieza"])
    return {ruta.relative_to(data).as_posix(): hashlib.md5(ruta.read_bytes()).hexdigest()
            for ruta in archivos}


def guardar_metadatos(bd, conteos):
    """Guarda un documento que describe la carga: cuándo, qué, con qué avisos y sus huellas.

    Se llama al final, solo si las comprobaciones salieron bien: así "carga" quiere
    decir "carga completa y comprobada".
    """
    documento = {
        "_id": "carga",
        "fecha_carga": datetime.now(timezone.utc),
        "periodo": periodo_de_los_datos(),
        # Desde el 26/11/2026 (análisis mensual).
        "version": "mensual",
        "medida": "Rendimientos en pesos y reales (sin inflación), comparados contra CETES 28. "
                  "La ganancia se mide por año y el riesgo (volatilidad, riesgo de pérdida, "
                  "caída máxima, meses con pérdida y peor mes) por mes.",
        "documentos_por_coleccion": conteos,
        "archivos_origen": {
            **{i["nombre"]: str(i["archivo"].relative_to(CARPETA_PROYECTO)) for i in COLECCIONES},
            **{nombre: str(ruta.relative_to(CARPETA_PROYECTO)) for nombre, ruta, _ in DOCUMENTOS_JSON},
        },
        "fuentes": "Banco de México, Banco Central Europeo, FRED (Reserva Federal de St. "
                   "Louis), OCDE, Wikipedia, Yahoo Finance y Damodaran (NYU Stern), este último "
                   "solo para comprobar",
        "cita": CITA,
        "avisos": AVISOS,
        "no_incluye": "Datos crudos, precios mensuales de Yahoo Finance ni la tabla de "
                      "rendimientos mensuales (uso académico).",
        "huellas_resultados": huellas_resultados(),
    }
    reemplazar_coleccion(bd, "metadatos", [documento], [])
    print(f"   {'metadatos':<28} {1:>7,} documento")
