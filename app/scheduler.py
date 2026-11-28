
import logging
import os
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from main import main


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger(__name__)

TIMEZONE = ZoneInfo(
    os.getenv("SCHEDULE_TIMEZONE", "America/Hermosillo")
)

HOUR = int(os.getenv("SCHEDULE_HOUR", "13"))
MINUTE = int(os.getenv("SCHEDULE_MINUTE", "0"))


def ejecutar_ingesta():
    logger.info("Iniciando ingesta programada")

    try:
        main()
        logger.info("Ingesta finalizada correctamente")
    except Exception:
        logger.exception("Error durante la ingesta")


if __name__ == "__main__":
    scheduler = BlockingScheduler(timezone=TIMEZONE)

    scheduler.add_job(
        ejecutar_ingesta,
        trigger=CronTrigger(
            hour=HOUR,
            minute=MINUTE,
            timezone=TIMEZONE,
        ),
        id="ingesta_baches",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=3600,
    )

    logger.info(
        "Ingesta programada diariamente a las %02d:%02d (%s)",
        HOUR,
        MINUTE,
        TIMEZONE,
    )

    scheduler.start()
