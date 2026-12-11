# Inversiones con mayor ganancia y menor riesgo (2001-2025)

Proyecto ETL en Python que compara **938 inversiones de México y del mundo** y responde una
pregunta: **¿cuáles dieron la mayor ganancia con el menor riesgo?**

El programa descarga datos de 7 fuentes públicas, los limpia, calcula la ganancia y el riesgo de
cada inversión, guarda los resultados en MongoDB Atlas y los muestra en un tablero para alguien
sin conocimientos técnicos. Todo se mide **en pesos y ya descontando la inflación**, contra
**CETES a 28 días**.

![Portada del tablero, con la referencia y las mejores inversiones](documentacion/imagenes/resumen.jpg)

**Tecnologías:** Python 3.13, pandas, requests, BeautifulSoup, yfinance, MongoDB Atlas
(pymongo), Streamlit, Plotly, tkinter y PyInstaller.

## Qué se encontró

| | Periodo | Ganancia real al año | CETES 28 en los mismos años | Riesgo de pérdida |
|---|---|---|---|---|
| 🥇 Oro: la mejor relación entre ganancia y riesgo en la zona 🟢, sin contar empresas | 2005-2025 | 8.87 % | 2.15 % | 10.16 % |
| 🏢 Broadcom: la mejor relación entre las empresas | 2010-2025 | 38.61 % | 1.79 % | 14.51 % |
| 📈 S&P 500 con dividendos | 2001-2025 | 6.85 % | 2.34 % | 8.51 % |

El riesgo de pérdida de la inversión típica (la mediana) es de 17.99 %. Solo se analizan las
empresas que **hoy** están en cada índice, así que las que quebraron o salieron no aparecen
(sesgo de supervivencia) y las ganancias de las empresas salen más altas de lo que fueron en
conjunto.

| Los 3 tops | Mapa de calor |
|---|---|
| ![Las inversiones con mejor relación entre ganancia y riesgo](documentacion/imagenes/tops.jpg) | ![Qué inversiones se mueven juntas](documentacion/imagenes/mapa_calor.jpg) |

## Cómo funciona

```
Banxico, BCE, OCDE, FRED, Wikipedia, Yahoo Finance y Damodaran
  │
  │ 1. Extracción   extraccion/               ->  data/crudo/      (como llegaron)
  │ 2. Limpieza     Transformacion/limpieza/  ->  data/limpio/     (en pesos y sin inflación)
  │ 3. Análisis     Transformacion/analisis/  ->  data/analisis/   (medidas, tops y mapas de calor)
  │ 4. Carga        basedatos/                ->  MongoDB Atlas, base inversiones_u5
  ▼ 5. Tablero      tablero/                  ->  el navegador
```

`lanzador.py` hace los 5 pasos en orden, con una ventana de avance, y solo repite lo necesario:
la limpieza y el análisis si llegaron datos nuevos, y la carga si cambiaron los resultados. Si una
página no responde, usa los últimos datos guardados y dice cuál falló.

### Qué mide

| Medida | Cómo se calcula | En palabras |
|---|---|---|
| Ganancia | Promedio geométrico del rendimiento real de cada año | Cuánto creció el dinero cada año, en promedio |
| Volatilidad | Desviación estándar de los meses × √12 | Qué tanto sube y baja |
| Riesgo de pérdida | Semidesviación de los meses contra 0 × √12 | Qué tan fuerte cae en sus meses malos |
| Caída máxima | Mayor caída desde un punto alto, mes a mes | Lo más que llegó a perder antes de recuperarse |
| Relación entre ganancia y riesgo | (Ganancia − ganancia de CETES) ÷ riesgo de pérdida; con menos de 10 años, el riesgo se mezcla con el típico | Variante del índice de Sortino |

Con esas medidas se arman 3 tops (mejor relación entre ganancia y riesgo, mayor seguridad y
empresas con mayor ganancia), un semáforo (🟢 la mejor zona, 🟡 gana pero asusta, 🔴 no convino y
⚫ segura pero lenta) y 2 mapas de calor con la correlación de Pearson.

## Cómo correrlo

Se necesita Windows 10 u 11, Python 3.13 y dos llaves propias, las dos sin costo:
- un token de la API del SIE de Banxico;
- una base de datos en MongoDB Atlas (el plan M0 es gratuito).

**1. Instalar**, desde la carpeta del proyecto:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy documentacion\.env.example .env
```

**2. Llenar el archivo `.env`** con las dos llaves. El repositorio no incluye ninguna, y Git ignora
ese archivo para que no se publique.

**3. Correr todo** (la primera vez tarda de 12 a 25 minutos, porque descarga todos los datos; las
siguientes, de 2 a 5):

```
.venv\Scripts\python lanzador.py
```

También se puede correr cada etapa por separado, en este orden:

```
.venv\Scripts\python extraccion/main.py
.venv\Scripts\python Transformacion/limpieza/main.py
.venv\Scripts\python Transformacion/analisis/main.py
.venv\Scripts\python basedatos/main.py
.venv\Scripts\python -m streamlit run tablero/app.py
```

Los datos **no vienen en el repositorio** (ver "Fuentes y uso de los datos"): el programa los
descarga en `data/`.

### Construir el ejecutable

`construir.bat` crea `dist\Inversiones\Inversiones.exe`, que funciona con doble clic en una
computadora sin Python. **El ejecutable guarda adentro las llaves del `.env`**, así que no se debe
publicar ni compartir con cualquiera.

## Cómo está organizado

| Carpeta o archivo | Qué hace |
|---|---|
| `lanzador.py` | Punto de entrada: corre las etapas en orden, decide qué repetir, explica los problemas y abre el tablero |
| `ventana_carga/` | La ventana de avance: `avance.py` (porcentaje y mensajes) y `ventana.py` (tkinter) |
| `extraccion/` | Paso 1. Un módulo por fuente en `fuentes/`; `apoyo.py` tiene las peticiones, el respaldo y el registro de descargas |
| `Transformacion/limpieza/` | Paso 2. Un limpiador por fuente en `limpiadores/`; `unificar.py` pasa todo a pesos y quita la inflación |
| `Transformacion/analisis/` | Paso 3. Medidas, tops, semáforo, correlaciones, conclusiones y 11 comprobaciones de los resultados |
| `basedatos/` | Paso 4. Carga a MongoDB Atlas; se puede repetir sin duplicar |
| `tablero/` | Paso 5. El tablero de Streamlit, con 7 secciones en `paginas/` |
| `pruebas/` | Pruebas automáticas |
| `inversiones.spec` y `construir.bat` | Receta de PyInstaller y construcción del ejecutable |

Principios del diseño:
- **Etapas independientes:** cada una corre en su propio proceso y avisa si salió bien o mal.
- **Fallo temprano:** al leer un archivo se revisa que tenga las columnas necesarias. Si algo
  falta, el programa se detiene con un mensaje claro.
- **Los datos crudos no se modifican:** los errores se corrigen en la limpieza, y cada corrección
  queda anotada en un reporte.

## Pruebas

```
.venv\Scripts\python pruebas/prueba_unitaria.py
```

Son 45 revisiones de las funciones de cálculo, con números revisados a mano. No necesitan internet
ni datos. Las demás pruebas de la carpeta revisan el tablero, el lanzador, la ventana de avance y
qué pasa cuando una fuente no responde; cada archivo explica su uso al principio.

## Fuentes y uso de los datos

| Fuente | Qué aporta | Cómo se obtiene |
|---|---|---|
| Banco de México (SIE) | CETES (28, 91, 182 y 364 días), dólar FIX e inflación (INPC) | API con token |
| Banco Central Europeo (BCE) | Euro, libra y yen contra el peso | API pública |
| OCDE (CC BY 4.0) | Índices de las bolsas de México, EE. UU., Reino Unido, Alemania, zona euro y Japón | API pública |
| FRED, Reserva Federal de St. Louis | Tasas del T-Bill a 3 meses, del bono a 10 años y de los bonos de empresas (BAA, © Moody's) | CSV público |
| Wikipedia (CC BY-SA 4.0) | Las empresas de 6 índices (S&P 500, IPC, FTSE 100, DAX, EURO STOXX 50 y Nikkei 225) | Scraping |
| Yahoo Finance | Precios mensuales de las empresas, bitcoin, S&P 500 con dividendos y oro | yfinance |
| Damodaran (NYU Stern) | Rendimientos anuales, solo para comprobar los datos de FRED y Yahoo | Scraping |

- **Yahoo Finance restringe el acceso automatizado y la redistribución de sus datos.** Este
  proyecto los usó con fines académicos y autorización del docente, y por eso no se publican aquí.
  Quien corra el programa debe revisar los términos de uso de cada fuente.
- Se pide lo mínimo para no sobrecargar los sitios: datos mensuales, lotes de 25 empresas, pausas
  entre peticiones y una caché para no repetir lo que ya se tiene. En Wikipedia, Damodaran y FRED
  se respeta el `robots.txt`.

Limitaciones: además del sesgo de supervivencia, los índices de la OCDE no incluyen dividendos y los
rendimientos mensuales de los bonos se estiman a partir de tasas. El detalle está en la sección 7
del tablero.

**Los resultados se basan en el pasado: no garantizan el futuro ni son una recomendación de
inversión.**

## Autor

Rodrigo Montes de la Cruz, Ingeniería en Sistemas Computacionales, Instituto Tecnológico de la Costa
Grande (TecNM). Proyecto final de la materia Fuentes y técnicas de extracción de datos, 2026.
Todos los datos y su forma de obtenerlo son con fines academicos.
