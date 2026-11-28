
import csv
import json
import requests

from pathlib import Path

from validation import validar_dataset

from database import (
    get_connection,
    create_table,
    save_baches,
    year_already_processed,
)


BASE_URL = "https://bachometro.hermosillo.gob.mx/mapa/ajax"

HISTORICAL_YEARS = range(2021, 2026)
CURRENT_YEAR = 2026

REPORT_DIR = Path("/app/reports")


def fetch_baches(year):
    print(f"Consumiendo API para el año {year}...")

    response = requests.get(
        BASE_URL,
        params={"year": year},
        timeout=60,
    )

    response.raise_for_status()

    datos = response.json()

    if not isinstance(datos, list):
        raise ValueError(
            f"La API del año {year} no devolvió una lista"
        )

    return datos


def guardar_rechazados(rechazados, year):
    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    archivo = (
        REPORT_DIR /
        f"baches_rechazados_{year}.csv"
    )

    with archivo.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=[
                "indice",
                "id",
                "motivo",
                "registro",
            ],
        )

        writer.writeheader()

        for item in rechazados:
            writer.writerow({
                **item,
                "registro": json.dumps(
                    item["registro"],
                    ensure_ascii=False,
                ),
            })

    print(f"Reporte generado: {archivo}")


def procesar_year(connection, year, historical=False):
    print(f"\n{'=' * 45}")
    print(f"Procesando año: {year}")
    print(f"{'=' * 45}")

    # EXTRACT
    baches = fetch_baches(year)
    print(f"Registros recibidos: {len(baches)}")

    # VALIDATE
    validos, rechazados = validar_dataset(baches)

    print(f"Válidos: {len(validos)}")
    print(f"Rechazados: {len(rechazados)}")

    guardar_rechazados(rechazados, year)

    # No marcar una carga histórica incompleta
    if historical and rechazados:
        raise ValueError(
            f"El año {year} contiene registros rechazados. "
            "No se marcará como completado."
        )

    if not validos:
        raise ValueError(
            f"El año {year} no contiene registros válidos"
        )

    # LOAD
    insertados = save_baches(
        connection,
        validos,
        historical_year=year if historical else None,
    )

    print(f"Registros procesados en MySQL: {insertados}")
    print(f"Año {year} terminado correctamente")


def main():
    print("Iniciando pipeline de Bachómetro...")

    connection = get_connection()

    try:
        create_table(connection)

        # Cargar el año actual en cada ejecución
        procesar_year(
            connection,
            CURRENT_YEAR,
            historical=False,
        )

        # Cargar los años anteriores una sola vez
        for year in HISTORICAL_YEARS:

            if year_already_processed(connection, year):
                print(
                    f"Año {year} ya procesado. Omitiendo..."
                )
                continue

            procesar_year(
                connection,
                year,
                historical=True,
            )

    finally:
        connection.close()

    print("\nPipeline terminada correctamente")


if __name__ == "__main__":
    main()
