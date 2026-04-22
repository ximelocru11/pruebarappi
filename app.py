import os
import glob
from typing import List
from dateutil.parser import parse

import pandas as pd
import plotly.express as px
import streamlit as st

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None


# =========================
# Configuración general
# =========================
st.set_page_config(
    page_title="Dashboard de Disponibilidad de tiendas (Rappi)",
    page_icon="📊",
    layout="wide",
)

st.markdown(
        """
        <div style='display:flex;align-items:center;justify-content:space-between'>
            <div>
                <h1 style='margin:0'>📊 Dashboard de Disponibilidad de tiendas</h1>
                <p style='margin:0;color:#6c757d;font-size:14px'>Monitoreo y recomendaciones operativas (Rappi)</p>
            </div>
            <div style='text-align:right;color:#6c757d;font-size:12px'>
                <div>Local · Demo</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
)

# Espacio mayor debajo del header
st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)


# Habilitar debug para mostrar por qué se aceptan/descartan archivos (impreso en terminal)
DEBUG = True

# =========================
# Utilidades
# =========================
USELESS_COLUMNS = [
    "Plot name",
    "metric (sf_metric)",
    "Value Prefix",
    "Value Suffix",
]


def is_probable_time_series_csv(df: pd.DataFrame) -> bool:
    """
    Verifica si el CSV parece tener timestamps como columnas.
    """
    candidate_cols = [col for col in df.columns if col not in USELESS_COLUMNS]
    if not candidate_cols:
        return False

    # Parse column names individually using dateutil to avoid pandas'
    # "Could not infer format" warning when formats vary across columns.
    success = 0
    total = 0

    for col in candidate_cols:
        # only try parsing strings
        if not isinstance(col, str):
            continue
        total += 1
        try:
            # allow fuzzy parsing to ignore locale parentheticals and extra text
            parse(col, fuzzy=True)
            success += 1
        except Exception:
            continue

    if total == 0:
        return False

    if DEBUG:
        print(f"    Parsed {success}/{total} candidate columns as timestamps")

    valid_ratio = success / total
    return valid_ratio > 0.5


def transform_wide_to_long(df: pd.DataFrame, source_name: str) -> pd.DataFrame:
    """
    Convierte un CSV en formato ancho (timestamps como columnas)
    a formato largo: timestamp, tiendas_disponibles.
    """
    df = df.drop(columns=USELESS_COLUMNS, errors="ignore")

    long_df = df.melt(var_name="timestamp", value_name="tiendas_disponibles")

    # Parsea los timestamps por valor usando dateutil para tolerar cabeceras verbosas
    def _parse_ts(x):
        try:
            if isinstance(x, pd.Timestamp):
                return x
            if pd.isna(x):
                return pd.NaT
            return parse(str(x), fuzzy=True)
        except Exception:
            # fallback to pandas coercion
            try:
                return pd.to_datetime(x, errors="coerce")
            except Exception:
                return pd.NaT

    long_df["timestamp"] = long_df["timestamp"].apply(_parse_ts)
    long_df["tiendas_disponibles"] = pd.to_numeric(long_df["tiendas_disponibles"], errors="coerce")
    long_df["source_file"] = source_name

    # diagnostics
    if DEBUG:
        parsed = long_df["timestamp"].notna().sum()
        total = len(long_df)
        print(f"    {source_name}: parsed {parsed}/{total} timestamps")

    long_df = long_df.dropna(subset=["timestamp", "tiendas_disponibles"])
    return long_df


@st.cache_data(show_spinner=True)
def load_all_data(data_folder: str) -> pd.DataFrame:
    """
    Carga y transforma todos los CSV de la carpeta data/.
    """
    csv_files = glob.glob(os.path.join(data_folder, "*.csv"))
    if not csv_files:
        if DEBUG:
            print("No CSV files found in", data_folder)
        return pd.DataFrame()

    all_dfs: List[pd.DataFrame] = []

    for file_path in csv_files:
        try:
            if DEBUG:
                print(f"Reading {file_path}")

            raw_df = pd.read_csv(file_path)

            if raw_df.empty:
                if DEBUG:
                    print(f"  Skipped (empty): {file_path}")
                continue

            if not is_probable_time_series_csv(raw_df):
                if DEBUG:
                    print(f"  Skipped (no time-like columns): {file_path}")
                continue

            transformed = transform_wide_to_long(raw_df, os.path.basename(file_path))

            if not transformed.empty:
                if DEBUG:
                    print(f"  Accepted: {file_path} -> {len(transformed):,} rows")
                all_dfs.append(transformed)

        except Exception as e:
            # Ignora archivos corruptos o con estructura inesperada
            if DEBUG:
                print(f"  Error reading {file_path}: {e}")
            continue

    if not all_dfs:
        if DEBUG:
            print("No valid CSVs found after scanning files.")
        return pd.DataFrame()

    final_df = pd.concat(all_dfs, ignore_index=True)
    final_df = final_df.drop_duplicates(subset=["timestamp", "tiendas_disponibles", "source_file"])
    final_df = final_df.sort_values("timestamp").reset_index(drop=True)

    # Features derivadas
    final_df["date"] = final_df["timestamp"].dt.date
    final_df["hour"] = final_df["timestamp"].dt.hour
    final_df["day_name"] = final_df["timestamp"].dt.day_name()

    return final_df


def generate_summary(df: pd.DataFrame) -> str:
    """
    Construye un contexto resumido para el chatbot.
    """
    if df.empty:
        return "No data available."

    max_row = df.loc[df["tiendas_disponibles"].idxmax()]
    min_row = df.loc[df["tiendas_disponibles"].idxmin()]

    hourly_avg = df.groupby("hour", as_index=False)["tiendas_disponibles"].mean()
    peak_hour = hourly_avg.loc[hourly_avg["tiendas_disponibles"].idxmax(), "hour"]
    low_hour = hourly_avg.loc[hourly_avg["tiendas_disponibles"].idxmin(), "hour"]

    daily_avg = df.groupby("date", as_index=False)["tiendas_disponibles"].mean()
    top_days = daily_avg.sort_values("tiendas_disponibles", ascending=False).head(3)

    summary = f"""
Resumen del dataset:
- Observaciones totales: {len(df):,}
- Rango de fechas: {df['timestamp'].min()} a {df['timestamp'].max()}
- Número de archivos fuente: {df['source_file'].nunique()}
- Máximo tiendas disponibles: {df['tiendas_disponibles'].max():,.2f} en {max_row['timestamp']}
- Mínimo tiendas disponibles: {df['tiendas_disponibles'].min():,.2f} en {min_row['timestamp']}
- Promedio tiendas disponibles: {df['tiendas_disponibles'].mean():,.2f}
- Mediana tiendas disponibles: {df['tiendas_disponibles'].median():,.2f}
- Desviación estándar: {df['tiendas_disponibles'].std():,.2f}
- Hora con mayor promedio de tiendas disponibles: {peak_hour}:00
- Hora con menor promedio de tiendas disponibles: {low_hour}:00

Top 3 días por promedio de tiendas disponibles:
{top_days.to_string(index=False)}
"""
    return summary


def ask_llm(question: str, context: str) -> str:
    """
    Llama a OpenAI usando la API key desde `st.secrets` o la variable de entorno.
    Devuelve la respuesta en texto.
    """
    # Prefer Streamlit secrets when running under Streamlit; fall back to env var
    api_key = None
    try:
        api_key = st.secrets.get("OPENAI_API_KEY") if hasattr(st, "secrets") else None
    except Exception:
        api_key = None

    if not api_key:
        api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        return (
            "No encontré la variable OPENAI_API_KEY. "
            "Configúrala en tu entorno o en .streamlit/secrets.toml para habilitar el chatbot."
        )

    if OpenAI is None:
        return "La librería openai no está instalada. Ejecuta: pip install openai"

    client = OpenAI(api_key=api_key)

    system_prompt = (
        "Eres un asistente dirigido a técnicos de operaciones de Rappi. Responde siempre en español. "
        "Prioriza claridad operativa, acciones concretas y cifras imprescindibles. "
        "Comienza con una respuesta directa y práctica (una línea). Evita encabezados formales tipo 'Métricas', 'Resumen' o 'Respuesta corta'. "
        "Incluye evidencia mínima (valores clave y método usado) y hasta 3 acciones operativas priorizadas. "
        "No inventes porcentajes ni estimaciones numéricas. Si propones un impacto numérico, muestra la fórmula y los datos usados para calcularlo; si no puede derivarse del dataset, evita cifras y describe el impacto cualitativamente. "
        "Si la información no puede derivarse de los datos, dilo claramente y sugiere qué datos hacen falta."
    )

    user_prompt = f"""
Contexto de negocio (Rappi):
En Rappi, la disponibilidad de tiendas impacta la experiencia de usuario y las operaciones. Se entrega a continuación un resumen del dataset para ayudar en decisiones operativas.

Resumen del dataset:
{context}

Pregunta del usuario:
{question}

Salida esperada:
- Empieza con una línea directa que responda la pregunta de forma práctica (una instrucción o dato accionable).
- Añade 1-2 líneas con la conclusión operativa (qué significa esto para operaciones).
    - Propone hasta 3 acciones concretas, cada una con prioridad (Alta/Media/Baja). No incluyas estimaciones numéricas inventadas; si incluyes un impacto numérico, explica exactamente cómo se calculó (fórmula y n). Si el impacto no puede calcularse a partir del dataset, describe el impacto de forma cualitativa.
    - Evidencia compacta: 1 línea con la métrica o método usado, fórmula breve y tamaño de muestra (ej.: media por hora, fórmula: mean(), n=10,234).
    - Indica 1 línea de limitaciones y siguiente paso requerido.

    Responde en lenguaje técnico-operativo, claro y directo, sin usar títulos como 'Métricas', 'Resumen' o 'Respuesta corta'. No repitas instrucciones internas al final.
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
    )

    return response.choices[0].message.content


# =========================
# Carga de datos
# =========================
DATA_FOLDER = "data"
df = load_all_data(DATA_FOLDER)

if df.empty:
    st.error(
        "No se encontraron CSV válidos en la carpeta `data/`. "
        "Asegúrate de poner ahí los archivos buenos."
    )
    st.stop()


# =========================
# Sidebar / filtros
# =========================
st.sidebar.header("Filtros")

# Métrica: si existe columna `metric`, dejar al usuario elegir
if "metric" in df.columns:
    metrics = sorted(df["metric"].dropna().unique().tolist())
    chosen_metric = st.sidebar.selectbox("Métrica", options=metrics)
    df = df[df["metric"] == chosen_metric].copy()

min_ts = df["timestamp"].min().to_pydatetime()
max_ts = df["timestamp"].max().to_pydatetime()

# Presets rápidos de rango
preset = st.sidebar.radio("Rango rápido", ("Todo", "Últimas 24h de los datos", "Últimos 7d de los datos", "Personalizado"), index=0)
if preset == "Todo":
    date_default = (min_ts, max_ts)
elif preset == "Últimas 24h de los datos":
    date_default = (max_ts - pd.Timedelta(days=1), max_ts)
elif preset == "Últimos 7d de los datos":
    date_default = (max_ts - pd.Timedelta(days=7), max_ts)
else:
    date_default = (min_ts, max_ts)

date_range = st.sidebar.slider(
    "Rango de tiempo",
    min_value=min_ts,
    max_value=max_ts,
    value=date_default,
)

selected_files = st.sidebar.multiselect(
    "Archivos fuente",
    options=sorted(df["source_file"].unique().tolist()),
    default=sorted(df["source_file"].unique().tolist()),
)

filtered_df = df[
    (df["timestamp"] >= pd.Timestamp(date_range[0]))
    & (df["timestamp"] <= pd.Timestamp(date_range[1]))
    & (df["source_file"].isin(selected_files))
].copy()

if filtered_df.empty:
    st.warning("No hay datos para esos filtros.")
    st.stop()

# Botón para descargar los datos filtrados
csv_bytes = filtered_df.to_csv(index=False).encode("utf-8")
st.sidebar.download_button("Descargar datos filtrados (CSV)", data=csv_bytes, file_name="filtered_tiendas.csv", mime="text/csv")


# =========================
# KPIs
# =========================
max_row = filtered_df.loc[filtered_df["tiendas_disponibles"].idxmax()]
min_row = filtered_df.loc[filtered_df["tiendas_disponibles"].idxmin()]

col1, col2, col3, col4 = st.columns(4)
col1.metric("Observaciones", f"{len(filtered_df):,}")
col2.metric("Tiendas disponibles (máx)", f"{filtered_df['tiendas_disponibles'].max():,.0f}")
col3.metric("Tiendas disponibles (mín)", f"{filtered_df['tiendas_disponibles'].min():,.0f}")
col4.metric("Tiendas disponibles (prom)", f"{filtered_df['tiendas_disponibles'].mean():,.0f}")

st.markdown("---")
st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)


# =========================
# Gráfico principal
# =========================
st.subheader("Comportamiento temporal")

fig_main = px.line(
    filtered_df,
    x="timestamp",
    y="tiendas_disponibles",
    title="Tiendas disponibles a lo largo del tiempo",
    labels={"timestamp": "Fecha", "tiendas_disponibles": "Tiendas disponibles"},
)

st.plotly_chart(fig_main, use_container_width=True)


# =========================
# Gráficos secundarios
# =========================
left, right = st.columns(2)

with left:
    st.subheader("Promedio por hora")
    hourly_avg = filtered_df.groupby("hour", as_index=False)["tiendas_disponibles"].mean()

    fig_hour = px.bar(
        hourly_avg,
        x="hour",
        y="tiendas_disponibles",
        title="Promedio de tiendas disponibles por hora",
        labels={"hour": "Hora", "tiendas_disponibles": "Tiendas disponibles"},
    )
    st.plotly_chart(fig_hour, use_container_width=True)

with right:
    st.subheader("Promedio por día")
    daily_avg = filtered_df.groupby("date", as_index=False)["tiendas_disponibles"].mean()

    fig_day = px.line(
        daily_avg,
        x="date",
        y="tiendas_disponibles",
        title="Promedio de tiendas disponibles por día",
        labels={"date": "Fecha", "tiendas_disponibles": "Tiendas disponibles"},
    )
    st.plotly_chart(fig_day, use_container_width=True)


# =========================
# Insights automáticos
# =========================
st.subheader("Insights automáticos")

hourly_avg_sorted = hourly_avg.sort_values("tiendas_disponibles", ascending=False)
peak_hour = int(hourly_avg_sorted.iloc[0]["hour"])
lowest_hour = int(hourly_avg_sorted.iloc[-1]["hour"])

ins1, ins2, ins3 = st.columns(3)
ins1.info(f"📈 Pico máximo en **{max_row['timestamp']}** con Tiendas disponibles **{max_row['tiendas_disponibles']:,.0f}**")
ins2.info(f"📉 Punto mínimo en **{min_row['timestamp']}** con Tiendas disponibles **{min_row['tiendas_disponibles']:,.0f}**")
ins3.info(f"⏰ La hora con mayor promedio fue **{peak_hour}:00**, y la menor fue **{lowest_hour}:00**")


# =========================
# Tabla de picos
# =========================
st.subheader("Top 10 valores más altos (Tiendas disponibles)")

top_10 = filtered_df.sort_values("tiendas_disponibles", ascending=False).head(10)[
    ["timestamp", "tiendas_disponibles", "source_file"]
]
display_top_10 = top_10.rename(columns={
    "timestamp": "Fecha",
    "tiendas_disponibles": "Tiendas disponibles",
    "source_file": "Archivo fuente",
})
st.dataframe(display_top_10, use_container_width=True)


# =========================
# Chatbot
# =========================
st.markdown("---")
st.markdown("<div style='padding:16px;border:1px solid #e6e9ee;border-radius:8px;background:#fbfbfd'>", unsafe_allow_html=True)
st.subheader("🤖 Chatbot semántico")

st.write("Prueba preguntas como:")
st.write("- ¿Cuándo fue el pico más alto de tiendas disponibles?")
st.write("- ¿Qué patrones temporales observas?")
st.write("- ¿Qué hora suele tener más tiendas disponibles?")
st.write("- Resume los hallazgos más importantes")

question = st.text_input("Haz una pregunta sobre los datos")

if question:
    with st.spinner("Consultando al asistente…"):
        context = generate_summary(filtered_df)
        answer = ask_llm(question, context)
    st.markdown("<div style='margin-top:8px;'>" + answer + "</div>", unsafe_allow_html=True)

st.markdown("</div>", unsafe_allow_html=True)


# =========================
# Sección técnica / transparencia
# =========================
with st.expander("Notas técnicas"):
    st.write(
        """
- Los archivos fueron tratados como series temporales en formato ancho.
- Se transformaron a formato largo (`timestamp`, `tiendas_disponibles`) para facilitar el análisis.
- La métrica analizada representa el número de tiendas disponibles.
- El análisis se enfoca en patrones temporales, picos, caídas y tendencias.
"""
    )
