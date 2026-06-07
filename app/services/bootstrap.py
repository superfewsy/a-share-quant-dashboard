from __future__ import annotations

import structlog
from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User


logger = structlog.get_logger(__name__)


def ensure_initial_admin() -> None:
    if not settings.admin_email or not settings.admin_username or not settings.admin_password:
        return

    db = SessionLocal()
    try:
        admin_exists = db.scalar(select(User.id).where(User.is_admin.is_(True)).limit(1))
        if admin_exists:
            return

        admin = User(
            email=settings.admin_email.lower(),
            username=settings.admin_username,
            password_hash=hash_password(settings.admin_password),
            is_admin=True,
            is_active=True,
            risk_acknowledged=True,
            terms_accepted=True,
        )
        db.add(admin)
        db.commit()
        logger.info("initial_admin_created", username=admin.username, email=admin.email)
    except Exception:
        db.rollback()
        logger.exception("initial_admin_create_failed")
        raise
    finally:
        db.close()
