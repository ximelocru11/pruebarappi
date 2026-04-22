Rappi Dashboard
===============

Resumen
-------
Rappi Dashboard es una aplicación de análisis y visualización desarrollada con Streamlit. Su propósito es consolidar múltiples archivos CSV de disponibilidad en una única serie temporal, ofrecer gráficos interactivos, filtros y la posibilidad de exportar los resultados. Incluye además un asistente conversacional que utiliza la API de OpenAI para generar resúmenes y recomendaciones.

Descripción del proyecto
------------------------

A partir de un conjunto de archivos CSV que contienen datos de monitoreo de disponibilidad, se construyó un dashboard que permite:

- Visualizar el comportamiento de la disponibilidad en el tiempo
- Identificar patrones, picos y variaciones
- Analizar tendencias por hora y por día
- Consultar los datos usando lenguaje natural a través de un chatbot

Audiencia
---------
Este dashboard está dirigido a los técnicos de operaciones que están monitoreando las tiendas disponibles en Bogotá y Mexico pertenecientes a rappi

Entendimiento de los datos
--------------------------

El enunciado describe eventos de cambio de estado (online/offline) por tienda. Sin embargo, los datos proporcionados no estaban en formato de eventos individuales, sino como series temporales agregadas.

Cada archivo CSV representa un intervalo de aproximadamente 10 minutos de monitoreo de una métrica de disponibilidad.

Adicionalmente, los datos estaban en formato ancho (wide format), donde:
- Cada columna representa un timestamp
- Cada valor corresponde a una medición en ese momento

Proceso de transformación (ETL)
------------------------------

Para poder analizar los datos correctamente, se realizó un proceso de transformación que incluyó:

1. **Carga de múltiples archivos CSV**
2. **Limpieza de columnas irrelevantes**
3. **Transformación de formato ancho a formato largo (wide → long)**  
   - Cada fila pasa a representar un punto en el tiempo (`timestamp`, `value`)
4. **Conversión de timestamps a formato válido**
5. **Unificación de todos los archivos en un solo dataset**
6. **Ordenamiento temporal**

Este proceso permitió construir una serie temporal continua para análisis.

Dashboard
-----------------

El dashboard incluye las siguientes visualizaciones principales:

### 1. Comportamiento en el tiempo
Muestra la evolución de la métrica de disponibilidad a lo largo del tiempo.  
Permite identificar tendencias, picos y caídas.

### 2. Promedio por hora
Agrupa los datos por hora del día para identificar patrones horarios en la disponibilidad.

### 3. Promedio por día
Permite observar variaciones diarias y posibles tendencias entre días.

### 4. Métricas clave
- Valor máximo
- Valor mínimo
- Promedio general

Chatbot semántico
-----------------

Se integró un asistente conversacional basado en un modelo de lenguaje que permite:

Realizar preguntas en lenguaje natural
Obtener insights sobre los datos
Explorar el comportamiento temporal sin necesidad de conocimientos técnicos

Ejemplos de preguntas:

“¿Cuándo se presentó el valor máximo?”
“¿Qué patrones se pueden observar en los datos?”
“¿Qué hora tiene el mayor promedio de disponibilidad?”

Uso de AI
---------

La inteligencia artificial fue utilizada de dos formas principales:

### 1. Apoyo en desarrollo
Se utilizaron herramientas de AI para acelerar la construcción del código, especialmente en:
- Transformación de datos
- Estructuración del pipeline ETL

Siempre validando y entendiendo cada paso implementado.

### 2. Componente conversacional
Se integró un modelo de lenguaje (OpenAI) para permitir la interacción con los datos en lenguaje natural, mejorando la accesibilidad y exploración del dashboard.

Tecnologías utilizadas
----------------------

- **Python** → lenguaje principal
- **pandas** → procesamiento y transformación de datos
- **Streamlit** → construcción del dashboard web
- **Plotly** → visualización interactiva
- **OpenAI API** → chatbot semántico

Decisiones clave
----------------

- Se priorizó transformar los datos a un formato estructurado antes de analizarlos
- Se eligieron visualizaciones simples pero informativas para facilitar la interpretación
- Se incorporó un chatbot para mejorar la exploración del dataset
- Se evitó asumir la semántica exacta de la métrica, enfocando el análisis en su comportamiento temporal


Insights
--------

A partir del análisis se pueden observar:

- Variaciones en la disponibilidad a lo largo del tiempo
- Patrones horarios que indican momentos de mayor o menor actividad
- Picos y caídas que podrían corresponder a eventos relevantes o anomalías

Trabajo futuro
--------------

Algunas posibles mejoras incluyen:

- Detección automática de anomalías
- Modelos predictivos de disponibilidad
- Análisis más granular (si se dispone de datos por tienda)
- Alertas en tiempo real

Requisitos
----------
- Python 3.8 o superior
- Acceso a internet para instalar dependencias y utilizar la API de OpenAI

Instalación y ejecución (Windows, PowerShell)
------------------------------------------
1. Clonar el repositorio (si procede):

```powershell
git clone https://github.com/ximelocru11/dashboardrappi.git
cd dashboardrappi
```

2. Crear y activar un entorno virtual:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

3. Instalar dependencias:

```powershell
pip install streamlit pandas plotly python-dateutil openai
```

4. Configurar la credencial de OpenAI (obligatorio para el asistente):

Crear el archivo `.streamlit/secrets.toml` con la siguiente variable:

```toml
OPENAI_API_KEY="tu_api_key_de_openai_aqui"
```

Alternativamente, exporte la variable de entorno `OPENAI_API_KEY` en su sistema.

Importante: no incluya `secrets.toml` ni claves en el control de versiones.

Estructura principal del repositorio
----------------------------------
- `app.py` — punto de entrada de la aplicación Streamlit
- `data/` — CSVs de entrada (no versionar)
- `.streamlit/secrets.toml` — configuración local con la clave de OpenAI

Comprobaciones previas a la ejecución
------------------------------------
- Validar que `app.py` compile: `python -m py_compile app.py`
- Verificar que `venv/` y `data/` están listados en `.gitignore`
- Revisar que no existan claves expuestas en el historial de Git

Ejecutar la aplicación
----------------------

```powershell
streamlit run app.py
```

