"""
Escribe lo que se corrigió en cada fuente, en dos archivos con los mismos datos:

  - data/limpio/reporte_limpieza.md: para personas. Está en español sencillo
    porque sirve como evidencia de la limpieza.
  - data/limpio/resumen_limpieza.json: para los programas. basedatos/ lo sube
    a MongoDB Atlas y el tablero lo muestra en la sección "Cómo se hizo".

Ambos usan lo que fueron anotando las herramientas de limpieza: filas antes y
después, nulos y duplicados eliminados, registros excluidos con su motivo,
correcciones de escala, valores sospechosos, notas y archivos generados.
"""
import json
from datetime import date

from herramientas import ANIO_FIN, ANIO_INICIO, CARPETA_LIMPIO, reporte

ARCHIVO_RESUMEN = CARPETA_LIMPIO / "resumen_limpieza.json"


def bloque_fuente(fuente, datos):
    """Devuelve las líneas Markdown del apartado de una fuente."""
    lineas = [f"## {fuente}", "", "| Concepto | Cantidad |", "|---|---:|"]
    if datos["antes"]:
        lineas.append(f"| Filas leídas del archivo crudo | {datos['antes']:,} |")
    lineas += [
        f"| Filas en el resultado limpio | {datos['despues']:,} |",
        f"| Filas sin valor eliminadas | {datos['nulos']:,} |",
        f"| Duplicados exactos eliminados | {datos['dup_exactos']:,} |",
        f"| Duplicados por llave eliminados | {datos['dup_llave']:,} |",
        "",
    ]
    if datos["excluidos"]:
        lineas += ["**Registros que se dejaron fuera y por qué**", ""]
        for motivo, cantidad, ejemplos in datos["excluidos"]:
            mas = ", …" if cantidad > len(ejemplos) else ""
            lineas.append(f"- {motivo}: **{cantidad:,}**. Ejemplos: {', '.join(map(str, ejemplos))}{mas}")
        lineas.append("")
    if datos["correcciones"]:
        lineas += [
            "**Errores de escala corregidos en los precios de Yahoo** (detalle mes por mes "
            "en `correcciones_precios.csv`)", "",
            "| Empresa | Meses corregidos | Factor | Meses recortados | Recorte hasta | "
            "Años excluidos por diciembre no confiable |",
            "|---|---:|---|---:|---|---|",
        ]
        lineas += [f"| {c['clave']} | {c['meses_corregidos']} | {c['factores']} | "
                   f"{c['meses_recortados']} | {c['recorte_hasta']} | {c['anios_no_confiables']} |"
                   for c in datos["correcciones"]]
        lineas.append("")
    if datos["sospechosos"]:
        lineas += ["**Valores sospechosos (no se borraron, conviene revisarlos)**", ""]
        lineas += [f"- {texto}" for texto in datos["sospechosos"]]
        lineas.append("")
    if datos["notas"]:
        lineas += ["**Notas y decisiones**", ""]
        lineas += [f"- {texto}" for texto in datos["notas"]]
        lineas.append("")
    if datos["salidas"]:
        archivos = ", ".join(f"`{nombre}.csv` ({filas:,} filas)" for nombre, filas in datos["salidas"])
        lineas += [f"**Archivos generados:** {archivos}", ""]
    return lineas


def escribir_reporte(inversiones_por_categoria):
    """Escribe el reporte completo en data/limpio/reporte_limpieza.md."""
    lineas = [
        "# Reporte de limpieza y transformación",
        "",
        f"Generado el {date.today():%d/%m/%Y}. Periodo de análisis: años completos de "
        f"{ANIO_INICIO} a {ANIO_FIN}.",
        "",
        "Los archivos crudos de `data/crudo/` no se modificaron. Los datos limpios están en "
        "`data/limpio/`, en las subcarpetas `apoyo/`, `seguras/` y `generales/`, igual que los "
        "crudos; las tablas finales `rendimientos_anuales.csv` y `rendimientos_mensuales.csv` "
        "están en la raíz. No se inventaron ni rellenaron datos: lo que faltaba se dejó vacío "
        "o se excluyó, y aquí se explica por qué.",
        "",
        "## Inversiones que quedaron en el análisis",
        "",
        "| Categoría | Inversiones |",
        "|---|---:|",
    ]
    lineas += [f"| {categoria} | {cantidad:,} |"
               for categoria, cantidad in inversiones_por_categoria.items()]
    lineas.append("")
    for fuente, datos in reporte.items():
        lineas += bloque_fuente(fuente, datos)
    ruta = CARPETA_LIMPIO / "reporte_limpieza.md"
    ruta.write_text("\n".join(lineas), encoding="utf-8")
    print(f"   Reporte escrito en: {ruta}")


def _numero_simple(valor):
    """JSON no entiende los números de pandas (numpy.int64): los pasa a números de Python."""
    if hasattr(valor, "item"):
        return valor.item()
    raise TypeError(f"No se puede guardar en JSON: {valor!r}")


def escribir_resumen(inversiones_por_categoria):
    """Escribe data/limpio/resumen_limpieza.json con los mismos datos del reporte.

    Una entrada por fuente, en el mismo orden que el reporte. "filas_leidas"
    queda vacío (null) cuando la fuente no lee archivos crudos, como la tabla
    unificada; el reporte .md tampoco muestra esa fila en ese caso.
    """
    fuentes = [{
        "fuente": fuente,
        "filas_leidas": datos["antes"] or None,
        "filas_limpias": datos["despues"],
        "nulos_eliminados": datos["nulos"],
        "duplicados_exactos": datos["dup_exactos"],
        "duplicados_llave": datos["dup_llave"],
        "excluidos": [{"motivo": motivo, "cantidad": cantidad,
                       "ejemplos": [str(e) for e in ejemplos]}
                      for motivo, cantidad, ejemplos in datos["excluidos"]],
        "correcciones_escala": datos["correcciones"],
        "sospechosos": datos["sospechosos"],
        "notas": datos["notas"],
        "archivos": [{"nombre": f"{nombre}.csv", "filas": filas}
                     for nombre, filas in datos["salidas"]],
    } for fuente, datos in reporte.items()]
    resumen = {
        "generado": f"{date.today():%d/%m/%Y}",
        "periodo": f"{ANIO_INICIO}-{ANIO_FIN}",
        "inversiones_por_categoria": inversiones_por_categoria,
        "fuentes": fuentes,
    }
    ARCHIVO_RESUMEN.write_text(
        json.dumps(resumen, ensure_ascii=False, indent=1, default=_numero_simple),
        encoding="utf-8")
    print(f"   Resumen para el tablero escrito en: {ARCHIVO_RESUMEN}")
