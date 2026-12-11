"""
Comprueba que lo que quedó en MongoDB Atlas coincide con los archivos locales.

1. Cada colección tiene tantos documentos como filas su CSV.
2. No hay claves repetidas en las colecciones con llave (inversión, o
   inversión y año).
3. Algunos valores leídos de vuelta desde Atlas son iguales a los del CSV:
   la ganancia de CETES 28, los $10,000 en oro y el primer lugar del Top 1.
4. Cada JSON (conclusiones y resumen_limpieza) leído de vuelta desde Atlas es
   idéntico, campo por campo, a su archivo.

Devuelve una lista de problemas; vacía significa que todo salió bien.
"""
from cargar import leer_json
from herramientas import CARPETA_DATOS_ANALISIS, COLECCIONES, DOCUMENTOS_JSON, leer_csv

TOLERANCIA = 1e-6


def contar(bd, conteos):
    """Compara documentos en Atlas contra filas del archivo."""
    problemas = []
    for nombre, esperados in conteos.items():
        en_atlas = bd[nombre].count_documents({})
        if en_atlas != esperados:
            problemas.append(f"{nombre}: Atlas tiene {en_atlas:,} y el archivo {esperados:,}.")
    if not problemas:
        print(f"   OK: las {len(conteos)} colecciones tienen los mismos documentos que sus archivos.")
    return problemas


def repetidos(bd):
    """Busca claves repetidas en las colecciones que tienen índice único."""
    problemas = []
    for info in COLECCIONES:
        for campos, unico in info["indices"]:
            if not unico:
                continue
            # Agrupa por la llave y se queda con la primera que aparezca más de una vez.
            grupo = {"_id": {c: f"${c}" for c in campos}, "n": {"$sum": 1}}
            hay = list(bd[info["nombre"]].aggregate(
                [{"$group": grupo}, {"$match": {"n": {"$gt": 1}}}, {"$limit": 1}]))
            if hay:
                problemas.append(f"{info['nombre']}: claves repetidas, por ejemplo {hay[0]['_id']}.")
    if not problemas:
        print("   OK: ninguna colección tiene claves repetidas.")
    return problemas


def valores_conocidos(bd):
    """Lee de vuelta tres valores desde Atlas y los compara con los CSV."""
    problemas = []
    metricas = leer_csv(CARPETA_DATOS_ANALISIS / "metricas_inversiones.csv").set_index("clave")
    top1 = leer_csv(CARPETA_DATOS_ANALISIS / "top1_ganancia_riesgo.csv")

    pruebas = [
        ("CETES 28, ganancia real al año (%)", "metricas_inversiones", {"clave": "cetes_28"},
         "ganancia_anual_real_pct", metricas.loc["cetes_28", "ganancia_anual_real_pct"]),
        ("Oro, $10,000 se volvieron", "metricas_inversiones", {"clave": "oro"},
         "valor_final_10000", metricas.loc["oro", "valor_final_10000"]),
        ("Top 1, primer lugar", "top1_ganancia_riesgo", {"lugar": 1},
         "inversion", top1.loc[top1["lugar"] == 1, "inversion"].iloc[0]),
    ]
    for texto, coleccion, filtro, campo, esperado in pruebas:
        documento = bd[coleccion].find_one(filtro, {campo: 1})
        valor = documento.get(campo) if documento else None
        if isinstance(esperado, str):
            igual = valor == esperado
        else:
            igual = valor is not None and abs(valor - float(esperado)) < TOLERANCIA
        if igual:
            mostrado = f"{valor:,.2f}" if isinstance(valor, float) else valor
            print(f"   OK: {texto} en Atlas = {mostrado} (igual que el archivo).")
        else:
            problemas.append(f"{texto}: Atlas tiene {valor!r} y el archivo {esperado!r}.")
    return problemas


def documentos_json(bd):
    """Lee de vuelta cada JSON desde Atlas y lo compara completo con su archivo."""
    problemas = []
    for nombre, ruta, etapa in DOCUMENTOS_JSON:
        en_atlas = bd[nombre].find_one({"_id": nombre}, {"_id": 0})
        if en_atlas is None:
            problemas.append(f"{nombre}: no se encontró el documento en Atlas.")
        elif en_atlas != leer_json(ruta, etapa):
            problemas.append(f"{nombre}: el documento de Atlas no es igual a {ruta.name}.")
        else:
            print(f"   OK: {ruta.name} está en Atlas, idéntico al archivo.")
    return problemas


def verificar(bd, conteos):
    """Corre las cuatro comprobaciones y devuelve todos los problemas encontrados."""
    return contar(bd, conteos) + repetidos(bd) + valores_conocidos(bd) + documentos_json(bd)
