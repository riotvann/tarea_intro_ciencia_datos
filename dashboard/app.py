
import logging

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from dash import (
    Dash, Input, Output, State,
    ctx, dcc, html,
)
from hexmap import crear_mapa_hexagonal, dibujar_hexagonos
from forecast import cargar_modelo, preparar_semanas, pronosticar

from database import cargar_baches


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Dash(__name__)
server = app.server

CENTER = {"lat": 29.0729, "lon": -110.9559}

CARD = {
    "background": "white",
    "padding": "20px",
    "borderRadius": "12px",
    "border": "1px solid #e5e7eb",
    "marginBottom": "20px",
}


# ----------------------------------
# FUNCIONES AUXILIARES
# ----------------------------------

def figura_vacia(mensaje):
    fig = go.Figure()
    fig.update_layout(
        title=mensaje,
        template="plotly_white",
        height=400,
    )
    return fig


def filtrar_datos(df, year, start, end, colonias):
    df = df.copy()

    if year and year != "all":
        df = df[
            df["date"].dt.year == int(year)
        ]

    if start:
        df = df[
            df["date"] >= pd.to_datetime(start)
        ]

    if end:
        limite = pd.to_datetime(end) + pd.Timedelta(days=1)
        df = df[df["date"] < limite]

    if colonias:
        seleccionadas = set(map(int, colonias))

        df = df[
            df["neighborhoods"].apply(
                lambda ids: bool(
                    seleccionadas.intersection(ids)
                )
            )
        ]

    return df


def obtener_meses(df):
    fechas = df["date"].dropna()

    if fechas.empty:
        return []

    inicio = fechas.min().to_period("M")
    fin = fechas.max().to_period("M")

    return [
        str(m)
        for m in pd.period_range(
            inicio, fin, freq="M"
        )
    ]


def tarjeta(titulo, identificador):
    return html.Div([
        html.P(
            titulo,
            style={"color": "#64748b", "margin": 0},
        ),
        html.H2(
            id=identificador,
            style={"marginBottom": 0},
        ),
    ], style=CARD)


# ----------------------------------
# CREAR MAPA
# ----------------------------------


def crear_mapa(df, modo, df_referencia=None):

    if modo == "hexagonos":
        fig, cantidad = crear_mapa_hexagonal(
            df,
            df_referencia=df_referencia,
        )

        if fig is None:
            return (
                figura_vacia(
                    "No hay datos para este período"
                ),
                0,
            )

        return fig, cantidad

    # Mapa de puntos original
    df = df.dropna(
        subset=["latitude", "longitude"]
    ).copy()

    df = df[
        df["latitude"].between(-90, 90)
        & df["longitude"].between(-180, 180)
    ].copy()

    if df.empty:
        return (
            figura_vacia("No hay coordenadas"),
            0,
        )

    df["fecha_texto"] = (
        df["date"]
        .dt.strftime("%Y-%m-%d")
        .fillna("Sin fecha")
    )

    fig = px.scatter_map(
        df,
        lat="latitude",
        lon="longitude",
        hover_name="description",
        hover_data={
            "id": True,
            "fecha_texto": True,
            "latitude": False,
            "longitude": False,
        },
        center=CENTER,
        zoom=11,
        height=600,
        title="Ubicación de baches",
    )

    fig.update_traces(
        marker={
            "size": 6,
            "opacity": 0.65,
            "color": "#e45756",
        }
    )

    fig.update_layout(
        map_style="carto-positron",
        margin=dict(l=0, r=0, t=45, b=0),
        uirevision="mapa-puntos",
    )

    return fig, len(df)



# ----------------------------------
# LAYOUT
# ----------------------------------

app.layout = html.Div([

    html.H1("Bachómetro Hermosillo"),

    html.P(
        "Evolución temporal y geográfica de los registros"
    ),

    # FILTROS
    html.Div([

        html.Div([
            html.Label("Año"),
            dcc.Dropdown(
                id="filtro-year",
                options=[
                    {
                        "label": "Todos los años",
                        "value": "all",
                    },
                    *[
                        {"label": str(y), "value": str(y)}
                        for y in range(2021, 2027)
                    ],
                ],
                value="all",
                clearable=False,
            ),
        ]),

        html.Div([
            html.Label("Rango de fechas"),
            dcc.DatePickerRange(
                id="filtro-fechas",
                display_format="YYYY-MM-DD",
                clearable=True,
            ),
        ]),

        html.Div([
            html.Label("Colonia"),
            dcc.Dropdown(
                id="filtro-colonia",
                multi=True,
                placeholder="Todas las colonias",
            ),
        ]),

    ], style={
        "display": "grid",
        "gridTemplateColumns":
            "repeat(auto-fit, minmax(250px, 1fr))",
        "gap": "16px",
        "marginBottom": "20px",
    }),

    # INDICADORES
    html.Div([
        tarjeta("Total de baches", "total-baches"),
        tarjeta("Promedio diario", "promedio-diario"),
        tarjeta("Días con registros", "dias-registro"),
    ], style={
        "display": "grid",
        "gridTemplateColumns":
            "repeat(auto-fit, minmax(180px, 1fr))",
        "gap": "16px",
    }),

    # GRAFICA TEMPORAL
    html.Div([
        dcc.Graph(id="grafica-baches"),
    ], style=CARD),

    # MAPA ANIMADO
    html.Div([

        html.H2("Time-lapse geográfico"),

        html.P(
            "Visualiza la evolución acumulada de "
            "los baches a través del tiempo."
        ),

        html.Label("Tipo de visualización"),

        dcc.RadioItems(
            id="tipo-mapa",
            options=[
                {
                    "label": "Puntos",
                    "value": "puntos",
                },
                {
                    "label": "Hexágonos",
                    "value": "hexagonos",
                },
            ],
            value="hexagonos",
            inline=True,
            style={"margin": "15px 0"},
        ),

        html.Label("Período de visualización"),

        dcc.RadioItems(
            id="modo-temporal",
            options=[
                {"label": "Solo el mes", "value": "mensual"},
                {"label": "Acumulado", "value": "acumulado"},
            ],
            value="mensual",
            inline=True,
            style={"margin": "15px 0"},
        ),

        html.H3(id="mes-actual"),

        dcc.Graph(id="mapa-baches"),

        html.Div([
            html.Button(
                "▶ Reproducir",
                id="btn-play",
                n_clicks=0,
                style={
                    "padding": "10px 20px",
                    "cursor": "pointer",
                    "marginBottom": "15px",
                },
            ),

            dcc.Slider(
                id="slider-mes",
                min=0,
                max=0,
                step=1,
                value=0,
                marks={},
            ),

        ], style={"marginTop": "15px"}),

        html.P(
            id="total-mapa",
            style={"marginTop": "15px"},
        ),

    ], style=CARD),

    html.P(id="estado-dashboard"),

    html.Div([
        html.H2("Pronóstico semanal por hexágono"),
        html.P("Estimación de registros del Bachómetro para la semana posterior al último período completo de la fuente."),
        html.P(id="estado-pronostico"),
        dcc.Graph(id="mapa-pronostico"),
    ], style=CARD),

    # ESTADO DE ANIMACION
    dcc.Store(id="meses-disponibles", data=[]),
    dcc.Store(id="reproduciendo", data=False),

    # TIMER DE ANIMACION
    dcc.Interval(
        id="animacion",
        interval=1200,
        disabled=True,
        n_intervals=0,
    ),

    # ACTUALIZACION DESDE MYSQL
    dcc.Interval(
        id="actualizacion-db",
        interval=5 * 60 * 1000,
        n_intervals=0,
    ),

], style={
    "maxWidth": "1400px",
    "margin": "auto",
    "padding": "30px",
    "fontFamily": "Arial, sans-serif",
    "background": "#f8fafc",
})


# ----------------------------------
# OPCIONES DE COLONIAS
# ----------------------------------

@app.callback(
    Output("filtro-colonia", "options"),
    Input("actualizacion-db", "n_intervals"),
)
def actualizar_colonias(n):
    try:
        df = cargar_baches()
        colonias = set()

        for lista in df["neighborhoods"]:
            colonias.update(lista)

        return [
            {
                "label": f"Colonia ID {c}",
                "value": c,
            }
            for c in sorted(colonias)
        ]

    except Exception:
        logger.exception("Error cargando colonias")
        return []


# ----------------------------------
# PERIODOS DE LA ANIMACION
# ----------------------------------

@app.callback(
    Output("meses-disponibles", "data"),
    Input("filtro-year", "value"),
    Input("filtro-fechas", "start_date"),
    Input("filtro-fechas", "end_date"),
    Input("filtro-colonia", "value"),
    Input("actualizacion-db", "n_intervals"),
)
def actualizar_meses(year, start, end, colonias, n):
    try:
        df = cargar_baches()
        df = filtrar_datos(
            df, year, start, end, colonias
        )
        return obtener_meses(df)

    except Exception:
        logger.exception("Error obteniendo meses")
        return []


# ----------------------------------
# CONFIGURAR SLIDER
# ----------------------------------

@app.callback(
    Output("slider-mes", "max"),
    Output("slider-mes", "marks"),
    Input("meses-disponibles", "data"),
)
def configurar_slider(meses):
    if not meses:
        return 0, {}

    marcas = {
        i: mes
        for i, mes in enumerate(meses)
        if i == 0
        or i == len(meses) - 1
        or i % 6 == 0
    }

    return len(meses) - 1, marcas


# ----------------------------------
# REPRODUCCION
# ----------------------------------

@app.callback(
    Output("slider-mes", "value"),
    Output("reproduciendo", "data"),
    Output("btn-play", "children"),
    Input("btn-play", "n_clicks"),
    Input("animacion", "n_intervals"),
    Input("meses-disponibles", "data"),
    State("slider-mes", "value"),
    State("reproduciendo", "data"),
)
def controlar_animacion(
    clicks, ticks, meses, posicion, reproduciendo
):
    evento = ctx.triggered_id

    if not meses:
        return 0, False, "▶ Reproducir"

    ultimo = len(meses) - 1
    posicion = min(max(posicion or 0, 0), ultimo)

    # Cambió el período filtrado
    if evento == "meses-disponibles":
        return 0, False, "▶ Reproducir"

    # Usuario presionó reproducir o pausar
    if evento == "btn-play":
        if reproduciendo:
            return posicion, False, "▶ Reproducir"

        if posicion >= ultimo:
            posicion = 0

        return posicion, True, "⏸ Pausar"

    # Avance automático
    if evento == "animacion" and reproduciendo:
        if posicion >= ultimo:
            return posicion, False, "▶ Reproducir"

        siguiente = posicion + 1

        if siguiente >= ultimo:
            return siguiente, False, "▶ Reproducir"

        return siguiente, True, "⏸ Pausar"

    return posicion, reproduciendo, (
        "⏸ Pausar" if reproduciendo else "▶ Reproducir"
    )


@app.callback(
    Output("animacion", "disabled"),
    Input("reproduciendo", "data"),
)
def activar_temporizador(reproduciendo):
    return not reproduciendo


# ----------------------------------
# ACTUALIZAR GRAFICAS
# ----------------------------------

@app.callback(
    Output("total-baches", "children"),
    Output("promedio-diario", "children"),
    Output("dias-registro", "children"),
    Output("grafica-baches", "figure"),
    Output("mapa-baches", "figure"),
    Output("mes-actual", "children"),
    Output("total-mapa", "children"),
    Output("estado-dashboard", "children"),
    Input("filtro-year", "value"),
    Input("filtro-fechas", "start_date"),
    Input("filtro-fechas", "end_date"),
    Input("filtro-colonia", "value"),
    Input("tipo-mapa", "value"),
    Input("modo-temporal", "value"),
    Input("slider-mes", "value"),
    Input("meses-disponibles", "data"),
    Input("actualizacion-db", "n_intervals"),
)
def actualizar_dashboard(
    year, start, end, colonias, modo,
    modo_temporal, indice, meses, n
):
    try:
        df = cargar_baches()
        df = filtrar_datos(
            df, year, start, end, colonias
        )

        if df.empty:
            vacia = figura_vacia("Sin datos")

            return (
                "0", "0", "0",
                vacia, vacia,
                "Sin período",
                "0 puntos",
                "No hay datos para estos filtros",
            )

        # INDICADORES
        total = len(df)

        diarios = (
            df.dropna(subset=["date"])
            .assign(
                dia=lambda x: x["date"].dt.normalize()
            )
            .groupby("dia")
            .size()
            .reset_index(name="total")
            .sort_values("dia")
        )

        dias = len(diarios)
        promedio = (
            diarios["total"].mean()
            if dias else 0
        )

        fig_linea = px.line(
            diarios,
            x="dia",
            y="total",
            markers=True,
            title="Cantidad de baches por día",
            labels={
                "dia": "Fecha",
                "total": "Baches",
            },
        )

        fig_linea.update_layout(
            template="plotly_white"
        )

        # MAPA ACUMULATIVO
        if not meses:
            return (
                f"{total:,}",
                f"{promedio:.1f}",
                str(dias),
                fig_linea,
                figura_vacia("Sin fechas disponibles"),
                "Sin período",
                "0 puntos",
                "Datos cargados",
            )

        indice = min(
            max(int(indice or 0), 0),
            len(meses) - 1,
        )

        mes = pd.Period(
            meses[indice], freq="M"
        )

        periodos = df["date"].dt.to_period("M")

        if modo_temporal == "mensual":
            df_animado = df[
                periodos == mes
            ].copy()
        else:
            df_animado = df[
                periodos <= mes
            ].copy()

        fig_mapa, puntos = crear_mapa(
            df_animado,
            modo,
            df_referencia=df,
        )

        return (
            f"{total:,}",
            f"{promedio:.1f}",
            str(dias),
            fig_linea,
            fig_mapa,
            f"Período: {mes}",
            f"{puntos:,} puntos acumulados",
            f"Mostrando {total:,} registros filtrados",
        )

    except Exception:
        logger.exception("Error actualizando dashboard")
        vacia = figura_vacia("Error al cargar datos")

        return (
            "Error", "Error", "Error",
            vacia, vacia, "Error",
            "No disponible",
            "Revisa los logs del dashboard",
        )


@app.callback(
    Output("mapa-pronostico", "figure"),
    Output("estado-pronostico", "children"),
    Input("actualizacion-db", "n_intervals"),
)
def actualizar_pronostico(_):
    try:
        modelo = cargar_modelo()
    except FileNotFoundError:
        mensaje = "Modelo pendiente de entrenamiento. Ejecuta docker compose run --rm trainer."
        return figura_vacia("Pronóstico pendiente"), mensaje
    except (OSError, ValueError):
        logger.exception("Error leyendo el modelo")
        return figura_vacia("Pronóstico no disponible"), "Revisa los logs del dashboard."

    try:
        conteos = preparar_semanas(cargar_baches())
        semana, estimados = pronosticar(modelo, conteos)
        fin = semana + pd.Timedelta(days=6)
        periodo = f"{semana:%d/%m/%Y} al {fin:%d/%m/%Y}"
        fig = dibujar_hexagonos(
            estimados, "estimado", "Registros estimados",
            f"Pronóstico del {periodo}",
        )
        metricas = modelo["metricas"]
        mensaje = (
            f"{len(estimados):,} hexágonos · "
            f"Datos usados hasta la semana iniciada el {conteos.index[-1]:%d/%m/%Y} · "
            f"Modelo entrenado hasta {modelo['entrenado_hasta']} · "
            f"MAE de prueba {metricas['mae_modelo']:.3f} frente a "
            f"{metricas['mae_referencia']:.3f} de la semana previa"
        )
        return fig, mensaje
    except Exception:
        logger.exception("Error al generar el pronóstico")
        return figura_vacia("Pronóstico no disponible"), "Revisa los logs del dashboard."


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=8050,
        debug=False,
    )
