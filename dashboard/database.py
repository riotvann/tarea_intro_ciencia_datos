
import json
import os

import mysql.connector
import pandas as pd


def get_connection():
    return mysql.connector.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
    )


def normalizar_colonias(valor):
    if valor is None:
        return []

    if isinstance(valor, str):
        try:
            valor = json.loads(valor)
        except (ValueError, TypeError):
            return []

    if not isinstance(valor, list):
        return []

    resultado = []

    for item in valor:
        if isinstance(item, bool) or item is None:
            continue

        try:
            numero = int(item)
            if numero > 0 and str(item).strip() == str(numero):
                resultado.append(numero)
        except (TypeError, ValueError, OverflowError):
            continue

    return resultado


def cargar_baches():
    query = """
        SELECT
            id,
            latitude,
            longitude,
            `date`,
            description,
            neighborhoods
        FROM baches
    """

    connection = get_connection()

    try:
        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute(query)
            registros = cursor.fetchall()
        finally:
            cursor.close()
    finally:
        connection.close()

    columnas = [
        "id",
        "latitude",
        "longitude",
        "date",
        "description",
        "neighborhoods",
    ]

    df = pd.DataFrame(registros, columns=columnas)

    if df.empty:
        return df

    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce",
    )

    df["latitude"] = pd.to_numeric(
        df["latitude"],
        errors="coerce",
    )

    df["longitude"] = pd.to_numeric(
        df["longitude"],
        errors="coerce",
    )

    df["neighborhoods"] = df["neighborhoods"].apply(
        normalizar_colonias
    )

    df["description"] = df["description"].fillna(
        "Sin descripción"
    ).astype(str)

    return df
