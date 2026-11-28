"""Entrena, evalúa y guarda el modelo en un artefacto JSON."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from sklearn.linear_model import PoissonRegressor
from sklearn.metrics import mean_absolute_error

from database import cargar_baches
from forecast import FEATURES, MODEL_PATH, inferir, preparar_semanas, preparar_variables


def ajustar(datos):
    regresion = PoissonRegressor(alpha=0.01, max_iter=500)
    regresion.fit(np.log1p(datos[FEATURES].to_numpy()), datos["observado"])
    return {
        "variables": FEATURES,
        "intercepto": float(regresion.intercept_),
        "coeficientes": regresion.coef_.tolist(),
    }


def main():
    conteos = preparar_semanas(cargar_baches())
    datos = preparar_variables(conteos)
    fechas = datos.index.get_level_values("semana")
    semanas = fechas.unique().sort_values()
    if len(semanas) < 12:
        raise ValueError("Se requieren al menos 12 semanas con variables utilizables")

    corte = semanas[int(len(semanas) * 0.8)]
    entrenamiento = datos.loc[fechas < corte]
    prueba = datos.loc[fechas >= corte]

    evaluado = ajustar(entrenamiento)
    metricas = {
        "fin_entrenamiento": entrenamiento.index.get_level_values("semana").max().date().isoformat(),
        "inicio_prueba": corte.date().isoformat(),
        "fin_prueba": semanas[-1].date().isoformat(),
        "filas_prueba": len(prueba),
        "mae_modelo": mean_absolute_error(prueba["observado"], inferir(evaluado, prueba)),
        "mae_referencia": mean_absolute_error(prueba["observado"], prueba["semana_previa"]),
    }

    modelo = ajustar(datos)
    modelo["entrenado_hasta"] = semanas[-1].date().isoformat()
    modelo["metricas"] = metricas
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=MODEL_PATH.parent, delete=False) as archivo:
        json.dump(modelo, archivo, indent=2, allow_nan=False)
    Path(archivo.name).replace(MODEL_PATH)
    print(json.dumps(modelo, indent=2))


if __name__ == "__main__":
    main()
