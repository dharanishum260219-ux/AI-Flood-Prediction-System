from typing import Literal
from pydantic import BaseModel, Field

class PredictionRequest(BaseModel):
    model: Literal["xgboost", "random_forest"] = "xgboost"
    rainfall_24h_mm: float = Field(ge=0, le=1000)
    rainfall_72h_mm: float = Field(ge=0, le=2000)
    river_level_m: float = Field(ge=0, le=100)
    river_level_change_m: float = Field(ge=-30, le=30)
    elevation_m: float = Field(ge=-500, le=9000)
    slope_deg: float = Field(ge=0, le=90)
    drainage_density: float = Field(ge=0, le=100)

class PredictionResponse(BaseModel):
    category: Literal["Low Risk", "Moderate Risk", "High Risk", "Severe Risk"]
    category_range: str
    probability: float
    probability_percent: float
    data_kind: str
    model: str
    disclaimer: str

class HealthResponse(BaseModel):
    status: str
    model_ready: bool
    data_kind: str
    models: dict[str, bool]
