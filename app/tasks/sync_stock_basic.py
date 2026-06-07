from __future__ import annotations

from datetime import datetime, timezone

import structlog

from app.db.session import SessionLocal
from app.models.sync_run import SyncRun
from app.repositories.stocks import upsert_stocks
from app.services.tushare_client import TushareClient


logger = structlog.get_logger(__name__)


def sync_stock_basic() -> int:
    started_at = datetime.now(timezone.utc)
    with SessionLocal() as db:
        run = SyncRun(job_name="sync_stock_basic", status="running", started_at=started_at)
        db.add(run)
        db.commit()
        db.refresh(run)

        try:
            client = TushareClient()
            frame = client.fetch_stock_basic(list_status="L")
            rows = upsert_stocks(db, frame)
            run.status = "success"
            run.rows_affected = rows
            run.finished_at = datetime.now(timezone.utc)
            run.message = "stock_basic synced"
            db.commit()
            logger.info("stock_basic_synced", rows=rows)
            return rows
        except Exception as exc:
            db.rollback()
            run.status = "failed"
            run.finished_at = datetime.now(timezone.utc)
            run.message = str(exc)
            db.add(run)
            db.commit()
            logger.exception("stock_basic_sync_failed", error=str(exc))
            raise


if __name__ == "__main__":
    rows = sync_stock_basic()
    print(f"Synced {rows} A-share stocks.")

