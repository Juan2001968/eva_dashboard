import os
import json
import pandas as pd
from dash import Dash, dcc, html, dash_table, Input, Output
import plotly.express as px

# ============================================================
# CONFIGURACIÓN
# ============================================================
DATA_PATH = os.getenv("DATA_PATH", "data/Evaluaciones_Agropecuarias_Municipales_EVA_20250918.csv")
GEOJSON_PATH = os.getenv("GEOJSON_PATH", "data/eva_departamental.geojson")
REGION_NAME_PROP = os.getenv("REGION_NAME_PROP", "NOMBRE_DPT")  # Ajusta si tu geojson tiene otro campo de nombre

# ============================================================
# CARGA DE DATOS
# ============================================================
df = pd.read_csv(DATA_PATH)
df.columns = [c.strip().lower() for c in df.columns]

def pick(colnames, candidates):
    for c in candidates:
        if c in colnames:
            return c
    return None

COL_YEAR = pick(df.columns, ['año','anio','year'])
COL_CROP = pick(df.columns, ['cultivo','producto'])
COL_DEPTO = pick(df.columns, ['departamento','dpto','nombre_dpt'])
COL_PROD = pick(df.columns, ['produccion_t','producción_t','produccion'])
COL_AREA = pick(df.columns, ['area_cosechada_ha','área_cosechada_ha','area'])
COL_REND = pick(df.columns, ['rendimiento_t_ha','rendimiento'])

for col in [COL_PROD, COL_AREA, COL_REND]:
    if col and df[col].dtype == 'O':
        df[col] = pd.to_numeric(df[col].astype(str).str.replace(',', '.', regex=False), errors='coerce')

if COL_REND is None and COL_PROD and COL_AREA:
    df['rendimiento_t_ha'] = df[COL_PROD] / df[COL_AREA]
    COL_REND = 'rendimiento_t_ha'

df[COL_DEPTO] = df[COL_DEPTO].astype(str)

with open(GEOJSON_PATH, 'r', encoding='utf-8') as f:
    geojson = json.load(f)

# ============================================================
# DASH APP
# ============================================================
app = Dash(__name__)
server = app.server

years_opts = sorted(df[COL_YEAR].dropna().unique()) if COL_YEAR else []
crop_opts = sorted(df[COL_CROP].dropna().unique()) if COL_CROP else []
dept_opts = sorted(df[COL_DEPTO].dropna().unique())

# ============================================================
# LAYOUT — ESTRUCTURA VISUAL
# ============================================================
app.layout = html.Div([
    html.H1("📊 EVA — Dashboard Departamental", style={'textAlign': 'center', 'color': '#1B4F72'}),
    html.P("Visualiza la producción agropecuaria por departamento usando los datos EVA y tu GeoJSON del taller.",
           style={'textAlign': 'center', 'marginBottom': '30px'}),

    # ---- Filtros ----
    html.Div([
        html.Div([
            html.Label("Año"),
            dcc.Dropdown(
                id="f-year",
                options=[{'label': str(y), 'value': y} for y in years_opts],
                value=years_opts if years_opts else None,
                multi=True,
                placeholder="Todos los años"
            )
        ], style={'flex': '1', 'minWidth': '200px'}),

        html.Div([
            html.Label("Cultivo / Producto"),
            dcc.Dropdown(
                id="f-crop",
                options=[{'label': str(c), 'value': c} for c in crop_opts],
                value=crop_opts if crop_opts else None,
                multi=True,
                placeholder="Todos los cultivos"
            )
        ], style={'flex': '2', 'minWidth': '250px'}),

        html.Div([
            html.Label("Departamento"),
            dcc.Dropdown(
                id="f-depto",
                options=[{'label': d, 'value': d} for d in dept_opts],
                value=None,
                multi=True,
                placeholder="Todos los departamentos"
            )
        ], style={'flex': '2', 'minWidth': '250px'}),
    ], style={'display': 'flex', 'flexWrap': 'wrap', 'gap': '15px', 'marginBottom': '20px'}),

    html.Hr(),

    # ---- KPIs ----
    html.Div([
        html.Div([
            html.H3(id="kpi-prod", style={'margin': '0', 'color': '#2E86C1'}),
            html.Small("Producción total (t)")
        ], className="kpi"),

        html.Div([
            html.H3(id="kpi-area", style={'margin': '0', 'color': '#28B463'}),
            html.Small("Área cosechada total (ha)")
        ], className="kpi"),

        html.Div([
            html.H3(id="kpi-rend", style={'margin': '0', 'color': '#CA6F1E'}),
            html.Small("Rendimiento promedio (t/ha)")
        ], className="kpi"),

        html.Div([
            html.H3(id="kpi-regs", style={'margin': '0', 'color': '#7D3C98'}),
            html.Small("Registros")
        ], className="kpi"),
    ], style={
        'display': 'grid',
        'gridTemplateColumns': 'repeat(4, 1fr)',
        'gap': '20px',
        'marginBottom': '30px'
    }),

    html.Hr(),

    # ---- Mapa ----
    dcc.Graph(id="mapa", style={
        'height': '650px',
        'borderRadius': '12px',
        'boxShadow': '0 2px 8px rgba(0,0,0,0.15)',
        'marginBottom': '30px'
    }),

    # ---- Tabla ----
    html.H3("📋 Datos agregados por departamento"),
    dash_table.DataTable(
        id="tabla",
        page_size=12,
        sort_action="native",
        filter_action="native",
        style_table={'overflowX': 'auto', 'borderRadius': '10px'},
        style_cell={
            'fontFamily': 'Arial',
            'fontSize': '14px',
            'padding': '8px',
            'textAlign': 'center'
        },
        style_header={
            'backgroundColor': '#1B4F72',
            'color': 'white',
            'fontWeight': 'bold'
        },
        style_data={'backgroundColor': '#F8F9F9'}
    ),

], style={'padding': '25px 40px', 'backgroundColor': '#FBFCFC'})

# ============================================================
# CALLBACK — LÓGICA INTERACTIVA
# ============================================================
@app.callback(
    Output("kpi-prod", "children"),
    Output("kpi-area", "children"),
    Output("kpi-rend", "children"),
    Output("kpi-regs", "children"),
    Output("mapa", "figure"),
    Output("tabla", "data"),
    Output("tabla", "columns"),
    Input("f-year", "value"),
    Input("f-crop", "value"),
    Input("f-depto", "value"),
)
def update_dashboard(years, crops, deptos):
    _df = df.copy()
    if COL_YEAR and years:
        _df = _df[_df[COL_YEAR].isin(years)]
    if COL_CROP and crops:
        _df = _df[_df[COL_CROP].isin(crops)]
    if deptos:
        _df = _df[_df[COL_DEPTO].isin(deptos)]

    produccion = float(_df[COL_PROD].sum(skipna=True))
    area = float(_df[COL_AREA].sum(skipna=True))
    rendimiento = float(_df[COL_REND].mean(skipna=True))
    regs = int(len(_df))

    prod_txt = f"{produccion:,.0f}"
    area_txt = f"{area:,.0f}"
    rend_txt = f"{rendimiento:.2f}"
    regs_txt = f"{regs:,}"

    agg = (_df.groupby(COL_DEPTO)
              .agg(produccion_total=(COL_PROD,'sum'),
                   area_total=(COL_AREA,'sum'),
                   rendimiento_prom=(COL_REND,'mean'))
              .reset_index()
              .rename(columns={COL_DEPTO:'region'}))

    # Normalizamos nombres para asegurar coincidencia con GeoJSON
    agg["region"] = agg["region"].str.upper().str.normalize("NFKD").str.encode("ascii", errors="ignore").str.decode("utf-8")
    for f in geojson["features"]:
        f["properties"][REGION_NAME_PROP] = (
            f["properties"][REGION_NAME_PROP]
            .upper()
            .replace("Á","A").replace("É","E").replace("Í","I").replace("Ó","O").replace("Ú","U")
        )

    fig = px.choropleth(
        agg,
        geojson=geojson,
        featureidkey=f"properties.{REGION_NAME_PROP}",
        locations="region",
        color="produccion_total",
        hover_data={'area_total':':,.0f','rendimiento_prom':':.2f'},
        color_continuous_scale="YlGnBu",
        title="Producción Total por Departamento"
    )
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(
        margin=dict(l=0, r=0, t=40, b=0),
        paper_bgcolor='#FBFCFC',
        font=dict(color='#1B2631')
    )

    columns = [{"name": c, "id": c} for c in agg.columns]
    data = agg.to_dict('records')

    return prod_txt, area_txt, rend_txt, regs_txt, fig, data, columns

# ============================================================
# MAIN
# ============================================================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8050)), debug=True)
