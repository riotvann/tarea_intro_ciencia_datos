
import math

import pandas as pd
import plotly.express as px

from pyproj import Transformer


# Zona UTM 12N: adecuada para Hermosillo
GPS_TO_UTM = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:32612",
    always_xy=True,
)

UTM_TO_GPS = Transformer.from_crs(
    "EPSG:32612",
    "EPSG:4326",
    always_xy=True,
)

# Ancho horizontal de cada hexágono, en metros
HEX_WIDTH = 500

# Radio desde el centro hasta un vértice
HEX_SIZE = HEX_WIDTH / math.sqrt(3)


def redondear_hexagono(q, r):
    """Redondeo de coordenadas axiales hexagonales."""
    x = q
    z = r
    y = -x - z

    rx = round(x)
    ry = round(y)
    rz = round(z)

    dx = abs(rx - x)
    dy = abs(ry - y)
    dz = abs(rz - z)

    if dx > dy and dx > dz:
        rx = -ry - rz
    elif dy > dz:
        ry = -rx - rz
    else:
        rz = -rx - ry

    return int(rx), int(rz)


def obtener_celda(longitude, latitude):
    """Transformar coordenadas GPS a una celda hexagonal."""

    x, y = GPS_TO_UTM.transform(
        float(longitude),
        float(latitude),
    )

    q = (
        (math.sqrt(3) / 3 * x - y / 3)
        / HEX_SIZE
    )

    r = (2 * y / 3) / HEX_SIZE

    return redondear_hexagono(q, r)


def crear_poligono(q, r):
    """Generar los vértices GPS de un hexágono."""

    centro_x = HEX_SIZE * math.sqrt(3) * (
        q + r / 2
    )

    centro_y = HEX_SIZE * 1.5 * r

    vertices = []

    for i in range(6):
        angulo = math.radians(30 + 60 * i)

        x = centro_x + HEX_SIZE * math.cos(angulo)
        y = centro_y + HEX_SIZE * math.sin(angulo)

        lon, lat = UTM_TO_GPS.transform(x, y)

        vertices.append([lon, lat])

    # Cerrar polígono GeoJSON
    vertices.append(vertices[0])

    return vertices


def preparar_celdas(df):
    """Asignar una celda a cada registro geográfico."""

    df = df.dropna(
        subset=["latitude", "longitude"]
    ).copy()

    df = df[
        df["latitude"].between(-90, 90)
        & df["longitude"].between(-180, 180)
    ].copy()

    if df.empty:
        return df

    celdas = [
        obtener_celda(lon, lat)
        for lon, lat in zip(
            df["longitude"],
            df["latitude"],
        )
    ]

    df["hex_id"] = [
        f"{q}_{r}" for q, r in celdas
    ]

    return df


def contar_por_hexagono(df):
    if df.empty:
        return pd.DataFrame(
            columns=["hex_id", "cantidad"]
        )

    return (
        df.groupby("hex_id")
        .size()
        .reset_index(name="cantidad")
    )


def crear_geojson(hex_ids):
    features = []

    for hex_id in hex_ids:
        q, r = map(int, hex_id.split("_"))

        features.append({
            "type": "Feature",
            "id": hex_id,
            "properties": {
                "hex_id": hex_id,
            },
            "geometry": {
                "type": "Polygon",
                "coordinates": [
                    crear_poligono(q, r)
                ],
            },
        })

    return {
        "type": "FeatureCollection",
        "features": features,
    }


def crear_mapa_hexagonal(
    df,
    df_referencia=None,
):
    """
    df: registros del fotograma actual.
    df_referencia: todos los registros del período
    seleccionado para mantener fija la escala.
    """

    df = preparar_celdas(df)

    if df.empty:
        return None, 0

    conteos = contar_por_hexagono(df)

    fig = dibujar_hexagonos(conteos, "cantidad", "Baches", "Baches por hexágono", [0, 100])
    return fig, len(df)


def dibujar_hexagonos(conteos, columna, etiqueta, titulo, rango=None):
    geojson = crear_geojson(
        conteos["hex_id"].tolist()
    )

    fig = px.choropleth_map(
        conteos,
        geojson=geojson,
        locations="hex_id",
        featureidkey="id",
        color=columna,
        range_color=rango,
        color_continuous_scale="YlOrRd",
        center={
            "lat": 29.0729,
            "lon": -110.9559,
        },
        zoom=11,
        height=600,
        opacity=0.3,
        hover_data={
            "hex_id": False,
            columna: ":.2f" if columna == "estimado" else True,
        },
        labels={
            columna: etiqueta,
        },
        title=titulo,
    )

    fig.update_traces(
        marker_line_width=0.5,
        marker_line_color="white",
    )

    fig.update_layout(
        map_style="carto-positron",
        coloraxis_colorbar_title=etiqueta,
        margin=dict(l=0, r=0, t=45, b=0),
        uirevision="mapa-hexagonal",
    )

    return fig
