from __future__ import annotations

import logging
import signal

from apscheduler.schedulers.blocking import BlockingScheduler

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import check_db_connection

logger = logging.getLogger(__name__)


def heartbeat() -> None:
    """Periodic worker health check verifying database connectivity."""
    settings = get_settings()
    db_ok = False
    try:
        db_ok = check_db_connection()
    except Exception:
        logger.exception("Worker heartbeat database check failed")
    logger.info(
        "Worker heartbeat",
        extra={
            "database_ok": db_ok,
            "dry_run": settings.dry_run,
            "kill_switch": settings.kill_switch,
        },
    )


def create_scheduler() -> BlockingScheduler:
    """Create the APScheduler instance with Phase 0 heartbeat job."""
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(heartbeat, "interval", minutes=5, id="worker_heartbeat", replace_existing=True)
    return scheduler


def main() -> None:
    """Start the blocking worker scheduler."""
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info(
        "Worker starting up",
        extra={"dry_run": settings.dry_run, "kill_switch": settings.kill_switch},
    )
    heartbeat()

    scheduler = create_scheduler()

    def _shutdown(signum: int, _frame: object) -> None:
        logger.info("Worker shutting down", extra={"signal": signum})
        scheduler.shutdown(wait=False)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Worker stopped")


if __name__ == "__main__":
    main()
