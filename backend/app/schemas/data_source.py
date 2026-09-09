from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DataSourceCreate(BaseModel):
    provider_name: str
    api_key: str
    endpoint_url: str


class DataSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    provider_name: str
    endpoint_url: str
    status: str
    last_validated: datetime | None
    # api_key is intentionally never returned in responses (Security NFR:
    # "all API keys stored server-side; no user data sold")
