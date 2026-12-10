"""Pydantic models for the published FloodWatch OpenAPI contract."""
from datetime import date as Date, datetime
from enum import IntEnum
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

class ApiModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

class DataProvenance(ApiModel):
    data_source: str = Field(alias="dataSource")
    data_type: Literal["live", "historical", "forecast", "simulated", "unavailable", "mixed"] = Field(alias="dataType")
    is_simulated: bool = Field(alias="isSimulated")
    retrieved_at: datetime = Field(alias="retrievedAt")

class Health(ApiModel):
    status: Literal["ok", "degraded"]
    model_ready: bool = Field(alias="modelReady")
    database_ready: bool = Field(alias="databaseReady")

class Error(ApiModel):
    code: str | None = None
    message: str
    details: dict = Field(default_factory=dict)

class FloodRiskLevel(IntEnum):
    LOW = 0
    MEDIUM = 1
    HIGH = 2

class Weather(ApiModel):
    latitude: float
    longitude: float
    location: str | None = None
    observed_at: datetime = Field(alias="observedAt")
    temperature_c: float | None = Field(default=None, alias="temperatureC")
    temperature_mean_c: float | None = Field(default=None, alias="temperatureMeanC")
    dew_point_mean_c: float | None = Field(default=None, alias="dewPointMeanC")
    relative_humidity_mean_pct: float | None = Field(default=None, alias="relativeHumidityMeanPct", ge=0, le=100)
    wind_speed_max_kmh: float | None = Field(default=None, alias="windSpeedMaxKmh")
    wind_gusts_max_kmh: float | None = Field(default=None, alias="windGustsMaxKmh")
    wind_direction_dominant_deg: float | None = Field(default=None, alias="windDirectionDominantDeg", ge=0, le=360)
    conditions: str | None = None
    provenance: DataProvenance

class RainfallRecord(ApiModel):
    date: Date | None = None
    precipitation_mm: float | None = Field(default=None, alias="precipitationMm", ge=0)
    rain_mm: float | None = Field(default=None, alias="rainMm", ge=0)
    provenance: DataProvenance

class Rainfall(ApiModel):
    latitude: float | None = None
    longitude: float | None = None
    current_precipitation_mm: float | None = Field(default=None, alias="currentPrecipitationMm", ge=0)
    accumulated_rainfall_mm: float | None = Field(default=None, alias="accumulatedRainfallMm", ge=0)
    history: list[RainfallRecord] = Field(default_factory=list)
    forecast: list[RainfallRecord] = Field(default_factory=list)
    provenance: DataProvenance

class RiverGaugeReading(ApiModel):
    river: str | None = None
    basin: str | None = None
    location: str | None = None
    dhm_station: str | None = Field(default=None, alias="dhmStation")
    latitude: float | None = None
    longitude: float | None = None
    observed_at: datetime | None = Field(default=None, alias="observedAt")
    available: bool
    unavailable_reason: str | None = Field(default=None, alias="unavailableReason")
    water_level_m: float | None = Field(default=None, alias="waterLevelM")
    river_discharge_m3s: float | None = Field(default=None, alias="riverDischargeM3s")
    warning_threshold_m: float | None = Field(default=None, alias="warningThresholdM")
    threshold_status: Literal["below", "reached", "exceeded", "unavailable"] = Field(alias="thresholdStatus")
    provenance: DataProvenance

class MapMarker(ApiModel):
    latitude: float | None = None
    longitude: float | None = None
    label: str | None = None
    category: Literal["location", "river-gauge", "alert"] | None = None

class Location(ApiModel):
    location_id: str | None = Field(default=None, alias="locationId")
    name: str | None = None
    river: str | None = None
    basin: str | None = None
    dhm_station: str | None = Field(default=None, alias="dhmStation")
    latitude: float
    longitude: float
    elevation_m: float | None = Field(default=None, alias="elevationM")
    information: str | None = None
    marker: MapMarker | None = None

class PredictionRequest(ApiModel):
    date: datetime
    location: str | None = None
    river: str | None = None
    basin: str | None = None
    dhm_station: str | None = Field(default=None, alias="dhmStation")
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    elevation_m: float | None = Field(default=None, alias="elevationM")
    precipitation_mm: float = Field(alias="precipitationMm", ge=0)
    soil_moisture: float = Field(alias="soilMoisture0To100cmM3m3", ge=0, le=1)
    rain_mm: float = Field(alias="rainMm", ge=0)
    temperature_mean_c: float = Field(alias="temperatureMeanC")
    dew_point_mean_c: float | None = Field(default=None, alias="dewPointMeanC")
    precipitation_hours: float | None = Field(default=None, alias="precipitationHours", ge=0, le=24)
    relative_humidity_mean_pct: float = Field(alias="relativeHumidityMeanPct", ge=0, le=100)
    wind_speed_max_kmh: float | None = Field(default=None, alias="windSpeedMaxKmh", ge=0)
    wind_gusts_max_kmh: float | None = Field(default=None, alias="windGustsMaxKmh", ge=0)
    wind_direction_dominant_deg: float | None = Field(default=None, alias="windDirectionDominantDeg", ge=0, le=360)
    river_discharge_m3s: float = Field(alias="riverDischargeM3s", ge=0)
    provenance: DataProvenance

class Prediction(ApiModel):
    prediction_id: str = Field(alias="predictionId")
    location: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    flood_probability: float = Field(alias="floodProbability", ge=0, le=1)
    flood_risk_level: FloodRiskLevel = Field(alias="floodRiskLevel")
    flood_outcome: Literal[0, 1] = Field(alias="floodOutcome")
    model: str | None = None
    model_version: str | None = Field(default=None, alias="modelVersion")
    risk_probabilities: dict[str, float] | None = Field(default=None, alias="riskProbabilities")
    input_features: dict[str, float] | None = Field(default=None, alias="inputFeatures")
    warning: str | None = None
    consistency_warning: str | None = Field(default=None, alias="consistencyWarning")
    created_at: datetime = Field(alias="createdAt")
    provenance: DataProvenance

class ChartRainfallPoint(ApiModel):
    location_id: str = Field(alias="locationId")
    date: Date
    rain_mm: float | None = Field(default=None, alias="rainMm")
    precipitation_mm: float | None = Field(default=None, alias="precipitationMm")
    data_type: Literal["historical"] = Field(alias="dataType")
    provenance: DataProvenance

class ChartRiverPoint(ApiModel):
    location_id: str = Field(alias="locationId")
    observed_at: datetime = Field(alias="observedAt")
    water_level_m: float = Field(alias="waterLevelM")
    warning_threshold_m: float | None = Field(default=None, alias="warningThresholdM")
    threshold_status: Literal["below", "reached", "exceeded", "unavailable"] = Field(alias="thresholdStatus")
    provenance: DataProvenance

class ChartPredictionPoint(ApiModel):
    prediction_id: str = Field(alias="predictionId")
    location_id: str = Field(alias="locationId")
    created_at: datetime = Field(alias="createdAt")
    flood_probability: float = Field(alias="floodProbability", ge=0, le=1)
    flood_risk_level: FloodRiskLevel = Field(alias="floodRiskLevel")
    predicted_outcome: Literal[0, 1] = Field(alias="predictedOutcome")
    actual_outcome: Literal[0, 1] | None = Field(default=None, alias="actualOutcome")
    model: str
    provenance: DataProvenance

class ChartHistory(ApiModel):
    location_id: str | None = Field(default=None, alias="locationId")
    rainfall: list[ChartRainfallPoint]
    river_levels: list[ChartRiverPoint] = Field(alias="riverLevels")
    predictions: list[ChartPredictionPoint]

class AlertRequest(ApiModel):
    prediction_id: str | None = Field(default=None, alias="predictionId")
    risk_level: FloodRiskLevel = Field(alias="riskLevel")
    location: str = Field(min_length=1, max_length=120)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    message: str | None = None
    deduplication_key: str | None = Field(default=None, alias="deduplicationKey")
    channels: list[Literal["dashboard", "email", "sms"]] = Field(
        default_factory=lambda: ["dashboard"], min_length=1,
        json_schema_extra={"default": ["dashboard"], "uniqueItems": True},
    )

    @field_validator("channels")
    @classmethod
    def unique_channels(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("channels must not contain duplicates")
        return value

class NotificationDelivery(ApiModel):
    channel: Literal["dashboard", "email", "sms"]
    status: Literal["pending", "sent", "failed", "not_configured"]
    detail: str | None = None

class Alert(ApiModel):
    alert_id: str = Field(alias="alertId")
    prediction_id: str | None = Field(default=None, alias="predictionId")
    risk_level: FloodRiskLevel = Field(alias="riskLevel")
    location: str
    latitude: float | None = None
    longitude: float | None = None
    message: str | None = None
    created_at: datetime = Field(alias="createdAt")
    duplicate: bool = False
    deliveries: list[NotificationDelivery]
