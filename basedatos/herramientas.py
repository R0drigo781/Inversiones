"""
Herramientas comunes de la carga a MongoDB Atlas.

Rutas, lectura del archivo .env, conexión a Atlas, lectura de los CSV y la
lista de qué archivo va a qué colección. Sigue las mismas reglas que las otras
etapas: las rutas parten de la ubicación del programa (también si corre como
.exe), no de la carpeta desde donde se ejecuta el comando.

Seguridad: la cadena de conexión (con la contraseña) solo se lee del archivo
.env, que está en .gitignore. Nunca se escribe en el código ni se imprime.
"""
import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

import dns.exception
import dns.resolver
import pandas as pd
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError

sys.stdout.reconfigure(encoding="utf-8")  # evita caracteres raros en la consola

# ----------------------------------------------------------------------
# Rutas
# ----------------------------------------------------------------------
if getattr(sys, "frozen", False):
    CARPETA_PROYECTO = Path(sys.executable).resolve().parent
else:
    CARPETA_PROYECTO = Path(__file__).resolve().parent.parent
CARPETA_LIMPIO = CARPETA_PROYECTO / "data" / "limpio"
CARPETA_DATOS_ANALISIS = CARPETA_PROYECTO / "data" / "analisis" / "datos"  # CSV y conclusiones.json

load_dotenv(CARPETA_PROYECTO / ".env")

# ----------------------------------------------------------------------
# Configuración
# ----------------------------------------------------------------------
NOMBRE_BD = os.getenv("MONGODB_BD", "inversiones_u5")
TIEMPO_LIMITE_MS = 20_000   # espera máxima de Atlas en cada intento
INTENTOS_CONEXION = 2       # la primera conexión a veces falla por la red; se reintenta una vez
# Espera máxima de cada operación (por ejemplo, subir un lote de 1,000 documentos, que tarda
# 1-2 s). Sin esto, si Atlas corta la conexión a la mitad, pymongo espera hasta que Windows
# lo note (~9 min el 25/11/2026, fase 7). Con esto falla en 1 min y el lanzador reintenta.
TIEMPO_OPERACION_MS = 60_000
PAUSA_REINTENTO_S = 5
TAMANO_LOTE = 1_000         # documentos por envío a Atlas

CITA = "Datos: Yahoo Finance, uso académico"
AVISOS = [
    "Sesgo de supervivencia: las empresas son las que están HOY en cada índice.",
    "Los índices de la OCDE miden solo el precio, sin dividendos.",
    "Resultados basados en el pasado; no garantizan el futuro ni son "
    "recomendación de inversión.",
]

# Qué archivo va a qué colección y con qué índices.
#   indices: lista de (campos, único). Un índice único impide filas repetidas.
# No se suben data/crudo/ ni los precios mensuales de Yahoo: solo rendimientos
# calculados y resultados (condición de uso académico de Yahoo Finance).
# Colecciones que existieron antes y ya no se generan. Se borran al cargar, solo en
# esta base (NOMBRE_BD). "canastas_anuales" se quitó el 23/11/2026: las canastas de
# empresas tenían sesgo de supervivencia y se reemplazaron por índices oficiales.
COLECCIONES_VIEJAS = ["canastas_anuales"]
COLECCIONES = [
    {"nombre": "rendimientos_anuales", "archivo": CARPETA_LIMPIO / "rendimientos_anuales.csv",
     "indices": [(["clave", "anio"], True), (["categoria"], False)]},
    {"nombre": "empresas", "archivo": CARPETA_LIMPIO / "apoyo" / "empresas.csv",
     "indices": [(["ticker"], True)]},
    {"nombre": "metricas_inversiones", "archivo": CARPETA_DATOS_ANALISIS / "metricas_inversiones.csv",
     "indices": [(["clave"], True), (["categoria"], False)]},
    {"nombre": "top1_ganancia_riesgo", "archivo": CARPETA_DATOS_ANALISIS / "top1_ganancia_riesgo.csv",
     "indices": [(["lugar"], True)]},
    {"nombre": "top2_seguridad", "archivo": CARPETA_DATOS_ANALISIS / "top2_seguridad.csv",
     "indices": [(["lugar"], True)]},
    {"nombre": "top3_empresas", "archivo": CARPETA_DATOS_ANALISIS / "top3_empresas.csv",
     "indices": [(["lugar"], True)]},
    {"nombre": "crecimiento_10000", "archivo": CARPETA_DATOS_ANALISIS / "crecimiento_10000.csv",
     "indices": [(["clave", "anio"], True)]},
    {"nombre": "correlaciones_inversiones",
     "archivo": CARPETA_DATOS_ANALISIS / "correlaciones_inversiones.csv",
     "indices": [(["clave_a", "clave_b"], True)]},
    {"nombre": "correlaciones_factores", "archivo": CARPETA_DATOS_ANALISIS / "correlaciones_factores.csv",
     "indices": [(["clave", "factor"], True)]},
    {"nombre": "estadisticas_por_categoria",
     "archivo": CARPETA_DATOS_ANALISIS / "estadisticas_por_categoria.csv", "indices": []},
    {"nombre": "anios_de_crisis", "archivo": CARPETA_DATOS_ANALISIS / "anios_de_crisis.csv",
     "indices": []},
    {"nombre": "valores_extremos", "archivo": CARPETA_DATOS_ANALISIS / "valores_extremos.csv",
     "indices": []},
]
# Archivos JSON que se suben como UN solo documento, con _id igual al nombre de la
# colección: (colección, archivo, etapa que lo genera). Un JSON nuevo se agrega aquí.
DOCUMENTOS_JSON = [
    ("conclusiones", CARPETA_DATOS_ANALISIS / "conclusiones.json", "el análisis"),
    ("resumen_limpieza", CARPETA_LIMPIO / "resumen_limpieza.json", "la limpieza"),
]
# Columnas que siempre son texto (evita que un código como "7203" se lea como número).
COLUMNAS_TEXTO = {"clave": str, "clave_a": str, "clave_b": str, "ticker": str}


class ProblemaCarga(Exception):
    """Error esperado (falta configuración, archivos o conexión), con mensaje claro."""


# Redes que no dejan llegar a Atlas (26/11/2026: se encontró en las pruebas una red que
# bloquea el puerto 27017). El lanzador busca MARCA_RED para no reintentar: con esa
# red, esperar no sirve. Las páginas web sí funcionan en esas redes (usan el puerto 443).
MARCA_RED = "Esta red no permite conectarse a MongoDB Atlas"
CONSEJO_RED = ("Pasa en algunas redes de escuelas y empresas. Conéctate a otra red, por "
               "ejemplo los datos del celular, y vuelve a abrir el programa.")
MENSAJES_RED = {
    "sin_internet": "No hay conexión a internet, así que no se pudo llegar a MongoDB Atlas. "
                    "Revisa la conexión y vuelve a intentarlo.",
    "dns": f"{MARCA_RED}: no deja buscar el servidor de la base de datos (la consulta DNS no "
           f"responde). {CONSEJO_RED}",
    "puerto": f"{MARCA_RED}: bloquea el puerto 27017, que usa la base de datos. {CONSEJO_RED}",
}


def servidores_atlas(uri):
    """Servidores del clúster como (nombre, puerto), o [] si no se pudieron encontrar.

    Con mongodb+srv:// hay que preguntarlos por DNS. Primero se pregunta con la librería
    (dnspython, la misma que usa pymongo); si no responde, con Windows (Resolve-DnsName),
    que en algunas redes sí llega. Devuelve también si los encontró la librería.
    """
    partes = re.match(r"mongodb(\+srv)?://(?:[^@/]*@)?([^/?]+)", uri or "")
    if not partes:
        return [], False
    if not partes.group(1):  # dirección estándar: los servidores vienen escritos
        return [(servidor.split(":")[0],
                 int(servidor.split(":")[1]) if ":" in servidor else 27017)
                for servidor in partes.group(2).split(",")], True
    nombre = f"_mongodb._tcp.{partes.group(2)}"
    try:
        return [(str(respuesta.target).rstrip("."), int(respuesta.port))
                for respuesta in dns.resolver.resolve(nombre, "SRV", lifetime=10)], True
    except (dns.exception.DNSException, OSError):  # la red no deja preguntar: se usa Windows
        pass
    try:
        orden = (f"Resolve-DnsName -Type SRV {nombre} -ErrorAction Stop | Where-Object "
                 "{$_.NameTarget} | Select-Object NameTarget,Port | ConvertTo-Json")
        salida = subprocess.run(["powershell", "-NoProfile", "-Command", orden],
                                capture_output=True, text=True, timeout=45,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        datos = json.loads(salida) if salida.strip() else []
        datos = datos if isinstance(datos, list) else [datos]
        return [(dato["NameTarget"], int(dato["Port"])) for dato in datos], False
    # Sin PowerShell, se tardó demasiado o respondió algo que no se entiende (28/11/2026:
    # solo estos errores; antes se atrapaba cualquiera y un error del código se escondía).
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return [], False


# Sitios comunes para saber si hay internet (no se usa la página de Atlas: hay redes que la
# bloquean y entonces parecería que no hay internet; visto el 26/11/2026).
SITIOS_INTERNET = [("www.google.com", 443), ("www.microsoft.com", 443)]


def _abre(servidor, puerto, espera=5):
    """True si se puede abrir una conexión. Prueba a lo más 2 direcciones del servidor."""
    try:
        direcciones = socket.getaddrinfo(servidor, puerto, type=socket.SOCK_STREAM)[:2]
    except OSError:
        return False
    for familia, tipo, protocolo, _, direccion in direcciones:
        try:
            with socket.socket(familia, tipo, protocolo) as conexion:
                conexion.settimeout(espera)
                conexion.connect(direccion)
                return True
        except OSError:
            continue
    return False


def diagnosticar_red(uri):
    """Por qué no se llegó a Atlas: "sin_internet", "dns", "puerto" o None (la red parece bien).

    1. ¿Hay internet? Se prueban sitios comunes (SITIOS_INTERNET).
    2. ¿Se encuentran los servidores del clúster? (DNS)
    3. ¿La red deja abrir su puerto (27017)?
    Con None, la causa es otra (contraseña, Network Access o Atlas en mantenimiento).
    Tarda alrededor de un minuto en una red mala. Nunca imprime la dirección ni la contraseña.
    """
    if not any(_abre(servidor, puerto) for servidor, puerto in SITIOS_INTERNET):
        return "sin_internet"
    servidores, por_libreria = servidores_atlas(uri)
    if not servidores:
        return "dns"
    if any(_abre(servidor, puerto) for servidor, puerto in servidores):
        # El puerto abre: si la librería no encontró los servidores, el problema es su DNS.
        return None if por_libreria else "dns"
    return "puerto"


def conectar():
    """Abre la conexión a Atlas y la prueba con un ping. Devuelve (cliente, base).

    Lanza ProblemaCarga con un mensaje en español si falta la cadena de
    conexión o Atlas no responde. El mensaje nunca incluye la contraseña.
    """
    uri = os.getenv("MONGODB_URI")
    if not uri:
        raise ProblemaCarga(
            "No hay conexión configurada: falta la línea MONGODB_URI en el archivo .env. "
            "Los CSV y el tablero funcionan igual; solo no se sube a MongoDB Atlas.")
    for intento in range(1, INTENTOS_CONEXION + 1):
        try:
            cliente = MongoClient(uri, serverSelectionTimeoutMS=TIEMPO_LIMITE_MS,
                                  socketTimeoutMS=TIEMPO_OPERACION_MS,
                                  appname="proyecto_inversiones_u5")
            cliente.admin.command("ping")
            return cliente, cliente[NOMBRE_BD]
        except PyMongoError as error:
            ultimo_error = type(error).__name__
            if intento < INTENTOS_CONEXION:
                print(f"   Atlas no respondió ({ultimo_error}). Reintentando en "
                      f"{PAUSA_REINTENTO_S} s...")
                time.sleep(PAUSA_REINTENTO_S)
    # ¿Es la red? (26/11/2026) Así el mensaje dice qué hacer, en lugar de solo "no se pudo".
    print("   Revisando por qué no se pudo llegar a Atlas (internet, DNS y puerto)...")
    motivo_red = diagnosticar_red(uri)
    if motivo_red:
        raise ProblemaCarga(f"{MENSAJES_RED[motivo_red]} Detalle: {ultimo_error}")
    if getattr(sys, "frozen", False):
        # Dentro del .exe no hay .env ni acceso a Atlas: el mensaje es para quien lo usa
        # (25/11/2026, fase 7).
        raise ProblemaCarga(
            "No se pudo conectar a MongoDB Atlas. Revisa la conexión a internet; si "
            "funciona, la base de datos puede estar en mantenimiento: vuelve a intentarlo "
            f"más tarde. Detalle: {ultimo_error}")
    raise ProblemaCarga(
        "No se pudo conectar a MongoDB Atlas. Revisa tu internet, que la "
        "contraseña del .env sea correcta y que tu IP esté en Network Access. "
        f"Detalle: {ultimo_error}")


def leer_csv(ruta):
    """Lee un CSV de resultados. Lanza ProblemaCarga si no existe."""
    if not ruta.exists():
        raise ProblemaCarga(f"No existe {ruta.relative_to(CARPETA_PROYECTO)}. "
                            "Corre primero la limpieza y el análisis.")
    # utf-8-sig quita la marca BOM que el CSV trae para Excel; si no, la
    # primera columna llegaría a MongoDB como "﻿nombre".
    return pd.read_csv(ruta, encoding="utf-8-sig", dtype=COLUMNAS_TEXTO)


def a_documentos(df):
    """Convierte una tabla en documentos de MongoDB (una fila = un documento).

    Las celdas vacías (NaN) se guardan como null, que es como MongoDB
    representa "sin dato".

    pandas guarda como decimal una columna de enteros que tiene vacíos (un
    año 2001 se volvería 2001.0). Esas columnas se regresan a enteros antes
    de subirlas.
    """
    df = df.copy()
    for col in df.select_dtypes(include="float").columns:
        valores = df[col].dropna()
        if not valores.empty and (valores == valores.round()).all():
            df[col] = df[col].astype("Int64")
    limpio = df.astype(object).where(df.notna(), None)
    return limpio.to_dict(orient="records")
