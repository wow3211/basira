from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database import get_db
from app.models.data_source import DataSource
from app.models.user import User
from app.schemas.data_source import DataSourceCreate, DataSourceOut
from app.services import alpha_vantage_client as av
from app.services import ai_analyst, sahmk_client

router = APIRouter(prefix="/api/admin/data-sources", tags=["admin-data-sources"])


def _validate_key(provider_name: str, api_key: str) -> bool:
    """Real validation for Alpha Vantage (a lightweight OVERVIEW ping) now
    that the client from Phase 3.3 exists; other providers (e.g. a future
    Yahoo Finance integration) still fall back to the blank-check stub until
    their own client is built."""
    if not (api_key and api_key.strip()):
        return False
    normalized = provider_name.lower().replace(" ", "").replace("-", "").replace("_", "")
    if "alphavantage" in normalized:  # also "Alpha Vantage Premium"
        return av.ping(api_key)
    if "sahmk" in normalized:
        return sahmk_client.ping(api_key)
    if "anthropic" in normalized or "claude" in normalized or api_key.strip().startswith("sk-ant-"):
        return ai_analyst.ping(api_key.strip())
    return True


@router.post("", response_model=DataSourceOut, status_code=status.HTTP_201_CREATED)
def configure_data_source(
    payload: DataSourceCreate, db: Session = Depends(get_db), _admin: User = Depends(require_admin)
):
    """UC10 - Manage API Keys / Data Sources."""
    if not _validate_key(payload.provider_name, payload.api_key):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid API key")

    existing = db.query(DataSource).filter(DataSource.provider_name == payload.provider_name).first()
    if existing:
        existing.api_key = payload.api_key
        existing.endpoint_url = payload.endpoint_url
        existing.status = "active"
        existing.last_validated = datetime.utcnow()
        db.commit()
        db.refresh(existing)
        return existing

    data_source = DataSource(
        provider_name=payload.provider_name,
        api_key=payload.api_key,
        endpoint_url=payload.endpoint_url,
        status="active",
        last_validated=datetime.utcnow(),
    )
    db.add(data_source)
    db.commit()
    db.refresh(data_source)
    return data_source


@router.get("", response_model=list[DataSourceOut])
def list_data_sources(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    return db.query(DataSource).all()
