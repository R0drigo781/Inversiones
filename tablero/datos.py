"""
Lectura de datos del tablero: desde MongoDB Atlas (base inversiones_u5).

El tablero lee las colecciones que subió basedatos/main.py. Para que sea
rápido:
  - la conexión se abre una sola vez (st.cache_resource); si el primer intento
    falla, se espera PAUSA_ENTRE_INTENTOS_S segundos y se vuelve a intentar
    (INTENTOS en total), porque la primera conexión a Atlas a veces falla, y
  - cada colección se lee una vez y se guarda en memoria por una hora
    (st.cache_data), así mover un filtro no vuelve a consultar Atlas.

Qué pasa si Atlas no responde (actualizado el 26/11/2026):
  - En todos lados, también dentro de Inversiones.exe: se usan los CSV locales que
    generó el análisis en esta misma computadora (son los mismos que se suben a
    Atlas). Cada página lo avisa arriba ("⚠️ No se pudo conectar a MongoDB Atlas…",
    con el motivo que deja el lanzador en INVERSIONES_SIN_ATLAS) y el menú lateral
    tiene el botón 🔄 Reintentar conexión. Antes, dentro del .exe solo se leía de
    Atlas (fase 5, decisión del 24/11), pero hay redes de escuelas y empresas que
    bloquean Atlas (puerto 27017) y ahí no se vería nada.
  - INVERSIONES_SOLO_ATLAS=1 deja el modo estricto (solo Atlas; si no responde,
    "⏳ Conectando con la base de datos…" y 🔄 Reintentar). Lo usan las pruebas.
"""
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError

# ----------------------------------------------------------------------
# Rutas y configuración
# ----------------------------------------------------------------------
if getattr(sys, "frozen", False):
    CARPETA_PROYECTO = Path(sys.executable).resolve().parent
else:
    CARPETA_PROYECTO = Path(__file__).resolve().parent.parent
load_dotenv(CARPETA_PROYECTO / ".env")

NOMBRE_BD = os.getenv("MONGODB_BD", "inversiones_u5")
TIEMPO_LIMITE_MS = 8_000   # cada intento espera a Atlas hasta 8 s
INTENTOS = 2               # si los 2 intentos fallan, se usa el respaldo
PAUSA_ENTRE_INTENTOS_S = 2
MINUTOS_EN_MEMORIA = 60    # cada colección se vuelve a leer de Atlas cada hora
# Modo estricto, solo Atlas: únicamente con INVERSIONES_SOLO_ATLAS=1 (pruebas). Desde el
# 26/11/2026 el .exe también usa los CSV locales si Atlas no responde (plan B).
SOLO_ATLAS = os.getenv("INVERSIONES_SOLO_ATLAS") == "1"
RESPALDO_CSV = not SOLO_ATLAS  # si Atlas no responde, se usan los CSV locales y se avisa

_DATOS = CARPETA_PROYECTO / "data" / "analisis" / "datos"
# Colección de Atlas -> archivo local equivalente (solo para el respaldo).
ARCHIVOS_LOCALES = {
    "metricas_inversiones": _DATOS / "metricas_inversiones.csv",
    "top1_ganancia_riesgo": _DATOS / "top1_ganancia_riesgo.csv",
    "top2_seguridad": _DATOS / "top2_seguridad.csv",
    "top3_empresas": _DATOS / "top3_empresas.csv",
    "crecimiento_10000": _DATOS / "crecimiento_10000.csv",
    "correlaciones_inversiones": _DATOS / "correlaciones_inversiones.csv",
    "correlaciones_factores": _DATOS / "correlaciones_factores.csv",
    "rendimientos_anuales": CARPETA_PROYECTO / "data" / "limpio" / "rendimientos_anuales.csv",
}
# Documentos únicos (en Atlas, un documento con _id = nombre) -> archivo local (respaldo).
ARCHIVOS_JSON = {
    "conclusiones": _DATOS / "conclusiones.json",
    "resumen_limpieza": CARPETA_PROYECTO / "data" / "limpio" / "resumen_limpieza.json",
}
COLUMNAS_TEXTO = {"clave": str, "clave_a": str, "clave_b": str, "ticker": str}


class SinDatos(Exception):
    """No se pudieron leer los datos ni de Atlas ni del respaldo local."""


# ----------------------------------------------------------------------
# Conexión
# ----------------------------------------------------------------------
@st.cache_resource(show_spinner="Conectando con MongoDB Atlas...")
def _conexion():
    """Devuelve (base de datos, None) si Atlas respondió, o (None, motivo) si no.

    Hace hasta INTENTOS intentos, con una pausa corta entre uno y otro.
    """
    uri = os.getenv("MONGODB_URI")
    if not uri:
        return None, "Falta MONGODB_URI, la dirección de la base de datos."
    motivo = ""
    for intento in range(1, INTENTOS + 1):
        cliente = None
        try:
            cliente = MongoClient(uri, serverSelectionTimeoutMS=TIEMPO_LIMITE_MS,
                                  appname="tablero_inversiones_u5")
            cliente.admin.command("ping")
            return cliente[NOMBRE_BD], None
        except PyMongoError as error:
            motivo = f"Atlas no respondió en {INTENTOS} intentos ({type(error).__name__})."
            if cliente is not None:
                cliente.close()
            if intento < INTENTOS:
                time.sleep(PAUSA_ENTRE_INTENTOS_S)
    return None, motivo


def reintentar_conexion():
    """Olvida la conexión y los datos guardados para volver a intentar con Atlas."""
    _conexion.clear()
    _leer.clear()
    _leer_filas.clear()
    _leer_documento.clear()
    estado.clear()


# ----------------------------------------------------------------------
# Lectura (con memoria de una hora)
# ----------------------------------------------------------------------
@st.cache_data(ttl=MINUTOS_EN_MEMORIA * 60, show_spinner="Leyendo datos...")
def _leer(nombre):
    """Una colección completa como tabla: de Atlas o, si no responde, de su CSV local.

    Si Atlas no responde o la colección está vacía, y se permite el respaldo (RESPALDO_CSV),
    lee el archivo de ARCHIVOS_LOCALES; si no, lanza SinDatos con el motivo. Streamlit la
    guarda en memoria una hora.
    """
    bd, motivo = _conexion()
    if bd is not None:
        documentos = list(bd[nombre].find({}, {"_id": 0}))
        if documentos:
            return pd.DataFrame(documentos)
        motivo = f"La colección {nombre} está vacía en Atlas."
    if not RESPALDO_CSV:
        raise SinDatos(f"No se pudieron leer los datos de MongoDB Atlas. {motivo}")
    ruta = ARCHIVOS_LOCALES[nombre]
    if not ruta.exists():
        raise SinDatos(f"{motivo} Tampoco existe el respaldo local {ruta.name}.")
    return pd.read_csv(ruta, encoding="utf-8-sig", dtype=COLUMNAS_TEXTO)


@st.cache_data(ttl=MINUTOS_EN_MEMORIA * 60, show_spinner="Leyendo datos...")
def _leer_documento(nombre):
    """Un documento único de Atlas (conclusiones o resumen_limpieza) como diccionario."""
    bd, motivo = _conexion()
    if bd is not None:
        documento = bd[nombre].find_one({"_id": nombre}, {"_id": 0})
        if documento:
            return documento
        motivo = f"No está el documento {nombre} en Atlas."
    ruta = ARCHIVOS_JSON[nombre]
    if not RESPALDO_CSV or not ruta.exists():
        raise SinDatos(f"No se pudo leer {nombre}. {motivo}")
    return json.loads(ruta.read_text(encoding="utf-8"))


@st.cache_data(ttl=MINUTOS_EN_MEMORIA * 60, show_spinner="Leyendo datos...")
def _leer_filas(nombre, clave):
    """Solo los documentos de una inversión (usa el índice clave+anio de Atlas: < 1 s).

    Leer completa rendimientos_anuales (20,981 filas) tarda unos 8 s; para una
    ficha basta con sus 25 filas. Con el respaldo local se filtra el CSV.
    """
    bd, _ = _conexion()
    if bd is not None:
        return pd.DataFrame(list(bd[nombre].find({"clave": clave}, {"_id": 0}).sort("anio", 1)))
    todas = _leer(nombre)
    return todas[todas["clave"] == clave].sort_values("anio").reset_index(drop=True)


def sin_datos(error):
    """Explica en la página por qué no hay datos y la detiene.

    Dentro del .exe (SOLO_ATLAS) no hay respaldo local, así que en lugar de un
    error se muestra un mensaje de espera con el botón 🔄 Reintentar (fase 5):
      - si Atlas no responde: "⏳ Conectando con la base de datos…";
      - si Atlas responde pero le faltan los datos: se explica que hay que
        volver a abrir Inversiones.exe para que los suba.
    Fuera del .exe se queda el mensaje de siempre ("😕 ...").
    """
    if SOLO_ATLAS:
        bd, motivo = _conexion()
        if bd is None or isinstance(error, PyMongoError):
            # El detalle técnico (por qué no respondió) va en el menú lateral, no aquí.
            st.info("⏳ **Conectando con la base de datos, espere un momento…**")
            st.caption("Todavía no hay conexión con MongoDB Atlas. Revisa que haya internet y "
                       "presiona 🔄 Reintentar.")
        else:
            st.warning("⏳ La base de datos respondió, pero todavía no tiene los resultados. "
                       "Cierra esta ventana y vuelve a abrir Inversiones.exe para subirlos.")
        if st.button("🔄 Reintentar", key="reintentar_pagina", type="primary"):
            reintentar_conexion()
            st.rerun()
    else:
        st.error(f"😕 {error}")
    st.stop()


def tabla(nombre):
    """Devuelve una colección como tabla. Si no hay datos, lo explica y detiene la página."""
    try:
        return _leer(nombre).copy()
    except (SinDatos, PyMongoError) as error:
        sin_datos(error)


def filas_de(nombre, clave):
    """Devuelve solo las filas de una inversión (puede venir vacía si no tiene datos)."""
    try:
        return _leer_filas(nombre, clave).copy()
    except (SinDatos, PyMongoError) as error:
        sin_datos(error)


def _documento(nombre):
    """Devuelve un documento único. Si no hay datos, lo explica y detiene la página."""
    try:
        return _leer_documento(nombre)
    except (SinDatos, PyMongoError) as error:
        sin_datos(error)


def conclusiones():
    """Devuelve conclusiones.json (frases en palabras sencillas)."""
    return _documento("conclusiones")


def resumen_limpieza():
    """Devuelve resumen_limpieza.json: qué hizo la limpieza con cada fuente."""
    return _documento("resumen_limpieza")


def periodo():
    """Años del análisis como texto, por ejemplo "2001-2025" (o None si no hay datos).

    Sale de resumen_limpieza, que escribe la limpieza con el último año completo,
    así que el título coincide con los datos y no con el reloj de la computadora
    (desde el 25/11/2026). A diferencia de resumen_limpieza(), nunca detiene la
    página: se usa en el título de la pestaña del navegador.
    """
    try:
        return _leer_documento("resumen_limpieza").get("periodo")
    except (SinDatos, PyMongoError):
        return None


# ----------------------------------------------------------------------
# Indicador de origen de los datos
# ----------------------------------------------------------------------
@st.cache_data(ttl=MINUTOS_EN_MEMORIA * 60, show_spinner=False)
def estado():
    """Dice de dónde vienen los datos, para el indicador del menú lateral.

    Devuelve un diccionario con:
      atlas (bool), base, fecha (texto, hora de esta computadora),
      documentos y colecciones (int o None) y motivo (por qué no se usa Atlas).
    """
    bd, motivo = _conexion()
    if bd is not None:
        meta = bd["metadatos"].find_one({"_id": "carga"}) or {}
        fecha = meta.get("fecha_carga")
        if fecha is not None:  # Atlas guarda la hora en UTC; se pasa a la hora local
            fecha = fecha.replace(tzinfo=timezone.utc).astimezone().strftime("%d/%m/%Y %H:%M")
        por_coleccion = meta.get("documentos_por_coleccion") or {}
        return {"atlas": True, "base": NOMBRE_BD, "fecha": fecha,
                "documentos": sum(por_coleccion.values()) or None,
                "colecciones": len(por_coleccion) + 1 if por_coleccion else None,  # + metadatos
                "motivo": None}
    archivo = ARCHIVOS_LOCALES["metricas_inversiones"]
    # Fecha en que el análisis escribió el archivo local (hora de esta computadora).
    fecha = (datetime.fromtimestamp(archivo.stat().st_mtime).strftime("%d/%m/%Y %H:%M")
             if archivo.exists() else None)
    return {"atlas": False, "base": NOMBRE_BD, "fecha": fecha, "documentos": None,
            "colecciones": None, "motivo": motivo}
