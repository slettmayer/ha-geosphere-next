"""Data models for the GeoSphere Austria Next integration.

Kept free of homeassistant imports (see api.py).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Self


@dataclass(slots=True)
class ParameterSeries:
    """One parameter's series within a timeseries response."""

    name: str
    unit: str
    data: list[float | None]


@dataclass(slots=True)
class GeoSphereResponse:
    """Parsed GeoJSON timeseries response."""

    resource_id: str
    reference_time: datetime | None
    timestamps: list[datetime]
    parameters: dict[str, ParameterSeries]
    grid_longitude: float
    grid_latitude: float

    def series(self, name: str) -> list[float | None]:
        if name not in self.parameters:
            return [None] * len(self.timestamps)
        return self.parameters[name].data

    def value_at(self, name: str, index: int) -> float | None:
        data = self.series(name)
        if 0 <= index < len(data):
            return data[index]
        return None

    def as_dict(self) -> dict[str, Any]:
        """JSON-serializable form, read back by `from_dict`."""
        return asdict(self) | {
            "reference_time": (
                self.reference_time.isoformat() if self.reference_time else None
            ),
            "timestamps": [ts.isoformat() for ts in self.timestamps],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        reference_time = data["reference_time"]
        return cls(
            **data
            | {
                "reference_time": (
                    datetime.fromisoformat(reference_time) if reference_time else None
                ),
                "timestamps": [datetime.fromisoformat(ts) for ts in data["timestamps"]],
                "parameters": {
                    name: ParameterSeries(**series)
                    for name, series in data["parameters"].items()
                },
            }
        )


@dataclass(slots=True)
class HourlyForecast:
    """One processed AROME forecast hour. Units: °C, %, mm, m/s, °, hPa, J/kg, m."""

    datetime: datetime
    temperature: float | None
    humidity: float | None
    precipitation: float | None
    wind_speed: float | None
    wind_bearing: float | None
    wind_gust_speed: float | None
    cloud_coverage: float | None
    cape: float | None
    snow_limit: float | None = None
    dew_point: float | None = None
    # GeoSphere's `sy` code for the hour, and the HA condition mapped from it.
    weather_symbol: int | None = None
    condition: str | None = None
    # Stepped estimate derived from the C-LAEF ensemble tp percentiles
    # (0/30/70/95); GeoSphere publishes no probability.
    precipitation_probability: int | None = None
    # C-LAEF 90th percentiles behind the ensemble thunderstorm signal: CAPE
    # at the row's stamp (J/kg), precipitation over the row's hour (mm).
    ensemble_cape_p90: float | None = None
    ensemble_precipitation_p90: float | None = None


@dataclass(slots=True)
class ForecastData:
    """Processed forecast-coordinator data."""

    reference_time: datetime | None
    grid_latitude: float
    grid_longitude: float
    hourly: list[HourlyForecast] = field(default_factory=list)
    # "Step 0" snapshot for current-state fallbacks (first future-most hour).
    current: HourlyForecast | None = None
    # The C-LAEF run behind the rows' ensemble values; `None` without one.
    ensemble_reference_time: datetime | None = None


@dataclass(slots=True)
class AirQualityData:
    """Processed air-quality data (WRF-Chem forecast + daily European AQI).

    Concentrations are µg/m³; the AQI uses the EEA European Air Quality
    Index scale (1 = best … 6 = worst).
    """

    reference_time: datetime | None
    no2: float | None = None
    o3: float | None = None
    pm10: float | None = None
    pm25: float | None = None
    # Hourly forecast series per pollutant key ("no2", "o3", "pm10", "pm25").
    forecast: dict[str, list[tuple[datetime, float | None]]] = field(
        default_factory=dict
    )
    aqi_today: int | None = None
    aqi_tomorrow: int | None = None
    aqi_in_2_days: int | None = None


@dataclass(slots=True)
class CurrentConditions:
    """Merged current conditions (INCA → nowcast → AROME fallback chain)."""

    observed_at: datetime | None = None
    temperature: float | None = None
    apparent_temperature: float | None = None
    dew_point: float | None = None
    humidity: float | None = None
    pressure_hpa: float | None = None
    wind_speed: float | None = None
    wind_bearing: float | None = None
    wind_gust_speed: float | None = None
    precipitation_1h: float | None = None
    precipitation_type: int | None = None
    precipitation_kind: str | None = None
    is_precipitating: bool | None = None
    cloud_coverage: float | None = None
    global_radiation: float | None = None
    snow_limit: float | None = None
    cape: float | None = None
    weather_symbol: int | None = None
    condition: str | None = None
