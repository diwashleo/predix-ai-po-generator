from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class StoreBase(BaseModel):
    shopify_store_url: str

class StoreCreate(StoreBase):
    shopify_access_token: str

class StoreResponse(StoreBase):
    id: str
    subscription_status: str
    created_at: datetime
    
    class Config:
        from_attributes = True