from __future__ import annotations
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, Field
from .store import store, StoreModel

class Sample(StoreModel):
    id: Optional[int] = None
    name: str
    calibrations: List[Calibration] = Field(default_factory=list)

    def __init__(self, **data):
        super().__init__(**data)
        store.register(self)

class Calibration(StoreModel):
    id: Optional[int] = None
    name: str
    category: Optional[str] = None
    value: float
    uncertainty: Optional[float] = None
    date: Optional[datetime] = None
    sample_id: Optional[int] = None
    sample: Optional[Sample] = None

    def __init__(self, **data):
        super().__init__(**data)
        store.register(self)
