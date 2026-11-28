# Bachómetro Hermosillo — Pipeline de datos y dashboard geográfico

Proyecto de ingeniería de datos que consume información de la API pública del **Bachómetro de Hermosillo**, valida los registros, los almacena en **MySQL** y permite explorar su distribución temporal y espacial en un dashboard desarrollado con **Python Dash y Plotly**.

> **Nota:** Este README describe la arquitectura y la estructura compartidas del proyecto. Las opciones exactas de `compose.yaml`, los nombres de variables de `.env` y la semántica de los campos deben verificarse contra la versión local de los archivos. La columna `date` se utiliza como fecha del registro; no se presupone que represente necesariamente la fecha de reporte ciudadano.

## Artículo en Medium

[Del Bachómetro de Hermosillo a un pronóstico semanal con Docker](https://medium.com/@jgamezl/del-bach%C3%B3metro-de-hermosillo-a-un-pron%C3%B3stico-semanal-con-docker-c5af77e3f76a)

## Arquitectura

![Diagrama de arquitectura](arquitectura.svg)

```mermaid
flowchart LR
    API["API Bachómetro<br/>/mapa/ajax?year=YYYY"] -->|HTTP GET · JSON| ETL["app · Python ETL<br/>main.py + validation.py + database.py"]
    SCH["scheduler · Python<br/>scheduler.py · diario"] -->|ejecuta main.py| ETL
    ETL -->|SQL · lectura/escritura| DB[("db · MySQL 8.4")]
    DB --- VOL[("Volumen mysql_data")]
    DB -->|SQL · datos históricos| TRAIN["trainer · regresión de Poisson"]
    TRAIN --> MODEL[("Volumen forecast_models")]
    MODEL -->|Coeficientes y métricas| DASH
    DB -->|SQL · consultas| DASH["dashboard · Dash + Plotly<br/>app.py + database.py + hexmap.py"]
    BROWSER["Navegador<br/>localhost:8050"] <-->|HTTP| DASH
    ETL -->|CSV de rechazados| REPORTS["reports/ · bind mount"]
```

**Servicios de Docker Compose:**

| Servicio | Imagen | Función | Ciclo de vida |
|---|---|---|---|
| `db` | `mysql:8.4` | Base de datos y persistencia | Continuo |
| `app` | Construida desde `./app/Dockerfile` | Ingesta manual, validación y carga | Termina al finalizar |
| `scheduler` | Construida desde `./app/Dockerfile` | Programa la ingesta periódica mediante `scheduler.py` | Continuo |
| `dashboard` | Construida desde `./dashboard/Dockerfile` | Aplicación web, análisis geográfico y pronóstico | Continuo |
| `trainer` | Construida desde `./dashboard/Dockerfile` | Entrenamiento y evaluación del pronóstico | Termina al guardar el modelo |

`app` y `scheduler` comparten **la misma definición de imagen Python** y ejecutan comandos diferentes; los archivos `.py` no son contenedores. Los servicios se comunican en la red interna de Compose usando `db` como nombre de host para MySQL.

## Estructura del proyecto

```text
.
├── app/
│   ├── database.py          # Conexión e inserción de registros
│   ├── Dockerfile           # Imagen Python de ingesta/scheduler
│   ├── main.py              # Orquestación de ingesta y validación
│   ├── requirements.txt     # Dependencias del ETL
│   ├── scheduler.py         # Programación de ejecuciones
│   └── validation.py        # Reglas de calidad de los datos
├── dashboard/
│   ├── app.py               # Layout, filtros y callbacks Dash
│   ├── database.py          # Consultas MySQL para visualizaciones
│   ├── Dockerfile           # Imagen Python del dashboard
│   ├── hexmap.py            # Agregación y render de hexágonos
│   ├── forecast.py          # Variables semanales e inferencia
│   ├── train_forecast.py    # Entrenamiento y evaluación temporal
│   └── requirements.txt     # Dependencias de visualización
├── mysql/
│   └── 01-init.sql          # Script SQL de inicialización (si está montado)
├── reports/
│   ├── baches_rechazados_2021.csv
│   ├── baches_rechazados_2022.csv
│   ├── baches_rechazados_2023.csv
│   ├── baches_rechazados_2024.csv
│   ├── baches_rechazados_2025.csv
│   ├── baches_rechazados_2026.csv
│   └── baches_rechazados.csv
├── .env                    # Configuración local, no subir a Git
├── .gitignore
├── compose.yaml             # Definición de los servicios
└── README.md
```

## Flujo de datos

1. **Extracción:** `app/main.py` consulta `https://bachometro.hermosillo.gob.mx/mapa/ajax?year=YYYY` y recibe JSON.
2. **Validación:** `app/validation.py` revisa IDs, coordenadas, fechas y estructura de los campos. Los registros rechazados se documentan en CSV dentro de `reports/`.
3. **Carga:** `app/database.py` inserta o actualiza registros en la tabla `baches` mediante su identificador único.
4. **Histórico:** la implementación descrita consulta 2021–2025 hasta registrar su importación como completada en `ingestion_history` y consulta 2026 en las ejecuciones habituales. Una carga fallida no debe marcarse como completada.
5. **Programación:** `app/scheduler.py` ejecuta la ingesta cada día mientras el servicio esté activo. La hora y la zona horaria deben revisarse en `compose.yaml` / `scheduler.py` (configuración trabajada: 13:00, `America/Hermosillo`).
6. **Visualización:** `dashboard/database.py` consulta MySQL; `dashboard/app.py` presenta indicadores, evolución por fecha y mapas. `hexmap.py` agrupa registros en hexágonos de tamaño métrico fijo.

## Requisitos

- Docker Engine + Docker Compose (o Docker Desktop).
- Acceso a Internet para consumir la API y descargar dependencias/imágenes.
- Puerto web **8050** disponible (salvo que se modifique en Compose).
- Un archivo `.env` con credenciales locales.

## Configuración

Crear `.env` en la raíz del proyecto (valores **de ejemplo**; usa contraseñas propias):

```dotenv
MYSQL_ROOT_PASSWORD=cambia_esta_contrasena_root
MYSQL_DATABASE=api_database
MYSQL_USER=baches
MYSQL_PASSWORD=cambia_esta_contrasena
```

El ETL y el dashboard reciben internamente las variables `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` y `DB_PASSWORD` configuradas en `compose.yaml`. Dentro de los contenedores, el host de MySQL es **`db`** y su puerto normalmente **3306**.

> Los scripts de `/docker-entrypoint-initdb.d/` y las variables `MYSQL_*` de inicialización de la imagen oficial de MySQL se aplican al **primer arranque de un directorio de datos vacío**. Cambiar `.env` o `mysql/01-init.sql` no modifica automáticamente una base de datos ya inicializada.

## Inicio rápido

Desde la raíz del proyecto:

```bash
# Levantar servicios y construir imágenes propias
docker compose up -d --build

# Revisar estado (incluye los contenedores terminados)
docker compose ps -a

# Seguir los logs del dashboard
docker compose logs -f dashboard
```

Abrir **http://localhost:8050** para explorar los resultados.

### Ejecutar la ingesta manualmente

```bash
docker compose run --rm app
```

Si `app` está configurado mediante un perfil `manual`, `docker compose run --rm app` permite ejecutarlo explícitamente sin dejarlo activo de forma continua.

### Ingesta programada

```bash
docker compose logs -f scheduler
```

La programación se realiza con `scheduler.py` (APScheduler), no mediante un cron instalado en el equipo anfitrión. **Docker y el contenedor scheduler deben estar funcionando a la hora programada**; no se recuperan automáticamente todas las ejecuciones omitidas mientras el equipo está apagado.

## Dashboard

El dashboard incluye, según la implementación descrita:

- Filtros por **año**, **rango de fechas** y **colonia** (inicialmente identificada por ID).
- Indicadores de total de registros, promedio por día con registros y días con registros.
- Serie temporal de registros por día.
- **Mapa de puntos**: un marcador por registro con coordenadas válidas.
- **Mapa hexagonal**: conteos por celda espacial calculada con `pyproj` (proyección UTM, EPSG:32612).
- **Time-lapse mensual**, con controles de reproducción y período mensual/acumulado si está habilitado en `app.py`.

El archivo `dashboard/hexmap.py` permite ajustar el ancho de hexágono mediante `HEX_WIDTH` (metros), la escala visual mediante `range_color` y la transparencia mediante `opacity`. La escala colorea **cantidad de registros por hexágono**; no mide gravedad del bache ni implica que el bache siga sin repararse.

## Pronóstico semanal y ciclo de MLOps

El dashboard estima cuántos registros del Bachómetro habrá por hexágono de 500 m
en la semana posterior a la última semana completa considerada de la fuente.
La fecha del objetivo se muestra en el mapa, que puede corresponder a una semana
pasada si la ingesta está atrasada. La unidad es el registro del Bachómetro.
La semántica exacta de `date` sigue por confirmar.

1. **Datos y validación.** Tras la ingesta inicial, usa los registros validados de
   MySQL. Los conteos se agrupan en semanas de lunes a domingo usando la
   misma cuadrícula del mapa histórico. Se descartan la primera y última
   semana observadas para evitar bordes parciales. Una combinación
   semana–hexágono sin registros se contabiliza como cero. Si la fuente
   tiene interrupciones, esta regla puede confundir ausencia de datos con
   ausencia de actividad.
2. **Entrenamiento y evaluación.** La regresión de Poisson usa el conteo de
   la semana previa, la media de las cuatro anteriores y la media histórica.
   Para cada semana se incluyen solo hexágonos ya observados con anterioridad.
   Se entrena con el primer 80 % de las semanas utilizables y se evalúa con
   el 20 % posterior, simulando un pronóstico a un paso por semana. Se informa
   el error absoluto medio (MAE) por hexágono y semana, junto con el de
   repetir el conteo anterior. Después se ajusta el modelo desplegado con
   todas las semanas utilizables.
3. **Despliegue.** Desde la raíz del proyecto, tras configurar `.env`:

   ```bash
   docker compose up -d --build
   docker compose run --rm app
   docker compose build trainer
   docker compose run --rm trainer
   ```

   El entrenamiento imprime los coeficientes, las fechas y las métricas y
   guarda `/models/forecast.json` en el volumen `forecast_models`. Dash
   monta ese volumen en modo de solo lectura y usa el modelo en el apartado
   **Pronóstico semanal por hexágono** en `http://localhost:8050`.
4. **Monitoreo y mantenimiento.** El dashboard muestra las fechas de los
   datos y del entrenamiento y las métricas de la evaluación. Para
   investigar fallos de ingesta o inferencia, consulta
   `docker compose logs scheduler dashboard`. La ingesta se programa
   diariamente. Para actualizar el modelo, vuelve a ejecutar
   `docker compose run --rm trainer` y revisa las métricas impresas, tomando
   en cuenta su período de prueba. Dash lee el artefacto nuevo en el
   siguiente refresco de la página o del intervalo.

## Consultar MySQL

```bash
docker compose exec db mysql -u baches -p api_database
```

En el cliente SQL:

```sql
SHOW TABLES;
SELECT COUNT(*) FROM baches;
SELECT YEAR(`date`) AS anio, COUNT(*) AS total
FROM baches
GROUP BY YEAR(`date`)
ORDER BY anio;
SELECT * FROM ingestion_history ORDER BY year;
```

La última consulta requiere que se haya creado la tabla de seguimiento histórico. **El año de `date` puede diferir del año solicitado en el endpoint de la API**.

## Comandos útiles

```bash
# Ver logs del proceso de ingesta
docker compose logs --tail=100 app

# Reconstruir únicamente el dashboard tras cambiar su código
docker compose up -d --build --force-recreate dashboard

# Detener sin eliminar contenedores
docker compose stop

# Volver a iniciar contenedores detenidos
docker compose start

# Detener y eliminar contenedores/red, conservando volúmenes
docker compose down
```

> **Cuidado:** `docker compose down -v` elimina los volúmenes nombrados del proyecto, incluyendo los datos de MySQL si se alojan allí. Evítalo salvo que desees borrar la base.

## Diagnóstico de problemas

- **Dashboard: HTTP 500**: revisar `docker compose logs --tail=100 dashboard`. Los errores de callback suelen indicar diferencias entre el código del servidor y una pestaña antigua; recargar el dashboard después de recrear el servicio.
- **MySQL: `Unknown column`**: el esquema persistente no se actualiza automáticamente con `CREATE TABLE IF NOT EXISTS`; efectuar la migración SQL correspondiente.
- **MySQL: `Access denied`**: verificar credenciales en `.env` y recordar que las credenciales iniciales del volumen no cambian solo por recrear contenedores.
- **JSON `neighborhoods`**: serializar listas de Python con `json.dumps()` antes de enviarlas al campo `JSON` de MySQL.

## Consideraciones y siguientes pasos

- Versionar cambios de esquema SQL mediante migraciones, manteniendo datos existentes.
- Registrar ejecuciones diarias, errores y volúmenes cargados en una tabla de auditoría.
- Incorporar nombres reales de colonias mediante un catálogo de IDs.
- Agregar pruebas unitarias para validaciones y agrupación hexagonal.
- Optimizar el dashboard para consultar subconjuntos desde SQL si el volumen de datos crece.
- Confirmar la semántica de `date` y el significado de los registros antes de etiquetarlos como reportes o reparaciones.

## Seguridad

No incluir `.env`, contraseñas, respaldos de bases de datos ni datos sensibles en Git. Para acceso público, agregar autenticación, HTTPS, configuración segura de red y una política de uso adecuada para las teselas cartográficas utilizadas.
