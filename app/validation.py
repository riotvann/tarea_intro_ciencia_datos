
from datetime import date
from decimal import Decimal, InvalidOperation
import math


def validar_entero(valor, campo, obligatorio=True):
    if valor is None and not obligatorio:
        return None

    if isinstance(valor, bool):
        raise ValueError(f"{campo}: debe ser entero")

    try:
        numero = int(valor)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{campo}: no es un entero válido")

    if str(valor).strip() != str(numero):
        raise ValueError(f"{campo}: formato inválido")

    if numero <= 0:
        raise ValueError(f"{campo}: debe ser positivo")

    return numero


def validar_coordenada(valor, campo, minimo, maximo):
    try:
        numero = Decimal(str(valor))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"{campo}: coordenada inválida")

    if not numero.is_finite():
        raise ValueError(f"{campo}: valor no finito")

    if not minimo <= numero <= maximo:
        raise ValueError(f"{campo}: fuera de rango")

    return numero


def validar_fecha(valor):
    if not isinstance(valor, str):
        raise ValueError("date: debe ser texto")

    try:
        return date.fromisoformat(valor)
    except ValueError:
        raise ValueError("date: fecha inválida")


def validar_bache(bache):
    if not isinstance(bache, dict):
        raise ValueError("El registro no es un diccionario")

    id_bache = validar_entero(bache.get("id"), "id")

    latitude = validar_coordenada(
        bache.get("latitude"), "latitude", -90, 90
    )

    longitude = validar_coordenada(
        bache.get("longitude"), "longitude", -180, 180
    )

    fecha = validar_fecha(bache.get("date"))

    description = bache.get("description")

    if not isinstance(description, str) or not description.strip():
        raise ValueError("description: texto vacío o inválido")

    neighborhoods = bache.get("neighborhoods")

    if not isinstance(neighborhoods, list):
        raise ValueError("neighborhoods: debe ser una lista")

    colonias = [
        validar_entero(item, "neighborhood_id")
        for item in neighborhoods
    ]

    material = validar_entero(
        bache.get("material"),
        "material",
        obligatorio=False,
    )

    return {
        "id": id_bache,
        "latitude": latitude,
        "longitude": longitude,
        "date": fecha.isoformat(),
        "description": description.strip(),
        "neighborhoods": colonias,
        "material": material,
    }


def validar_dataset(baches):
    if not isinstance(baches, list):
        raise ValueError("La respuesta de la API no es una lista")

    validos = []
    rechazados = []
    ids_vistos = set()

    for indice, bache in enumerate(baches):
        try:
            limpio = validar_bache(bache)

            if limpio["id"] in ids_vistos:
                raise ValueError("id: duplicado en la respuesta")

            ids_vistos.add(limpio["id"])
            validos.append(limpio)

        except (ValueError, TypeError) as error:
            rechazados.append({
                "indice": indice,
                "id": (
                    bache.get("id")
                    if isinstance(bache, dict)
                    else None
                ),
                "motivo": str(error),
                "registro": bache,
            })

    return validos, rechazados
