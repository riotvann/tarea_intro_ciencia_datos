"""Preparación temporal e inferencia del pronóstico por hexágono."""

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from hexmap import preparar_celdas

MODEL_PATH = Path(os.getenv("FORECAST_MODEL_PATH", "/models/forecast.json"))
FEATURES = ["semana_previa", "media_4_semanas", "media_historica"]


def preparar_semanas(registros):
    celdas = preparar_celdas(registros.dropna(subset=["date"]))
    if celdas.empty:
        raise ValueError("No hay registros con fecha y coordenadas válidas")

    celdas["semana"] = celdas["date"].dt.to_period("W-SUN").dt.start_time
    conteos = celdas.groupby(["semana", "hex_id"]).size().unstack(fill_value=0)
    semanas = pd.date_range(conteos.index.min(), conteos.index.max(), freq="W-MON")

    # Excluir los extremos de la fuente, que pueden cubrir semanas parciales.
    return conteos.reindex(semanas, fill_value=0).iloc[1:-1]


def preparar_variables(conteos):
    previos = conteos.shift(1)
    observados = previos.cumsum().fillna(0).gt(0).stack()
    variables = pd.DataFrame({
        "semana_previa": previos.stack(),
        "media_4_semanas": previos.rolling(4).mean().stack(),
        "media_historica": previos.expanding().mean().stack(),
        "observado": conteos.stack(),
    }).dropna(subset=FEATURES)
    variables.index.names = ["semana", "hex_id"]
    return variables.loc[observados.reindex(variables.index, fill_value=False)]


def cargar_modelo():
    with MODEL_PATH.open(encoding="utf-8") as archivo:
        return json.load(archivo)


def inferir(modelo, variables):
    entradas = np.log1p(variables[modelo["variables"]].to_numpy())
    return np.exp(modelo["intercepto"] + entradas @ modelo["coeficientes"])


def pronosticar(modelo, conteos):
    if len(conteos) < 4:
        raise ValueError("Se requieren al menos cuatro semanas de datos")

    semana = conteos.index[-1] + pd.Timedelta(weeks=1)
    # La semana objetivo solo aporta el índice. Sus valores no son observaciones.
    extendido = conteos.reindex(conteos.index.append(pd.DatetimeIndex([semana])))
    variables = preparar_variables(extendido).loc[semana]

    return semana, pd.DataFrame({
        "hex_id": variables.index,
        "estimado": inferir(modelo, variables),
    })
