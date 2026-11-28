
import os
import json
import mysql.connector


def get_connection():
    return mysql.connector.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
    )


def create_table(connection):
    cursor = connection.cursor()

    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS baches (
                id INT PRIMARY KEY,
                latitude DECIMAL(11,8),
                longitude DECIMAL(11,8),
                description TEXT,
                neighborhoods JSON,
                material INT,
                date DATE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ingestion_history (
                year INT PRIMARY KEY,
                processed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                total_records INT NOT NULL
            )
        """)

        connection.commit()
    finally:
        cursor.close()


def year_already_processed(connection, year):
    cursor = connection.cursor()

    try:
        cursor.execute(
            "SELECT 1 FROM ingestion_history WHERE year = %s",
            (year,),
        )
        return cursor.fetchone() is not None
    finally:
        cursor.close()


def save_baches(connection, baches, historical_year=None):
    query = """
        INSERT INTO baches (
            id, latitude, longitude, description,
            neighborhoods, material, date
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            latitude = %s,
            longitude = %s,
            description = %s,
            neighborhoods = %s,
            material = %s,
            date = %s
    """

    cursor = connection.cursor()

    try:
        for bache in baches:
            valores = (
                bache["id"],
                bache["latitude"],
                bache["longitude"],
                bache["description"],
                json.dumps(bache["neighborhoods"]),
                bache["material"],
                bache["date"],
            )

            cursor.execute(
                query,
                valores + valores[1:],
            )

        # Solo para los años históricos.
        # Se registra al terminar las inserciones.
        if historical_year is not None:
            cursor.execute(
                """
                INSERT INTO ingestion_history (
                    year, total_records
                )
                VALUES (%s, %s)
                """,
                (historical_year, len(baches)),
            )

        # Los baches y el historial se confirman juntos.
        connection.commit()
        return len(baches)

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
