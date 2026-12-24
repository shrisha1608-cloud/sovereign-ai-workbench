"""Model choices made in the interface. Saved in the database and applied again at start-up."""
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.models import AppSetting

CHANGEABLE = ("TEXT_MODEL", "VISION_MODEL")

def load_app_settings(db: Session) -> None:
    for row in db.query(AppSetting).filter(AppSetting.key.in_(CHANGEABLE)):
        setattr(settings, row.key, row.value)

def save_app_setting(db: Session, key: str, value: str) -> None:
    db.merge(AppSetting(key=key, value=value))
    setattr(settings, key, value)
