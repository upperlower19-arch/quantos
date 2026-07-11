"""FRED macro economic data provider with disk caching."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import structlog

from quantos.config import Settings, get_settings

logger = structlog.get_logger()

FRED_SERIES = {
    "cpi_yoy": "CPIAUCSL",
    "unemployment": "UNRATE",
    "fed_funds_rate": "FEDFUNDS",
    "yield_10y": "DGS10",
    "yield_2y": "DGS2",
}


class FREDProvider:
    """Fetch macro series from FRED API with local file cache."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._cache_dir = Path(self._settings.data_cache_dir) / "fred"
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._ttl = timedelta(hours=12)

    @property
    def available(self) -> bool:
        return self._settings.fred_enabled and bool(self._settings.fred_api_key)

    def get_series(self, key: str) -> float | None:
        if key not in FRED_SERIES:
            return None
        if not self.available:
            return None
        series_id = FRED_SERIES[key]
        values = self._fetch_series(series_id)
        if not values:
            return None
        if key == "cpi_yoy":
            return self._cpi_yoy(values)
        return round(float(values[-1][1]), 3)

    def get_snapshot(self) -> dict[str, float | None]:
        return {
            "cpi_yoy": self.get_series("cpi_yoy"),
            "unemployment": self.get_series("unemployment"),
            "fed_funds_rate": self.get_series("fed_funds_rate"),
            "yield_10y": self.get_series("yield_10y"),
            "yield_2y": self.get_series("yield_2y"),
        }

    def _fetch_series(self, series_id: str) -> list[tuple[str, float]]:
        cache_path = self._cache_dir / f"{series_id}.json"
        if cache_path.exists():
            cached = json.loads(cache_path.read_text())
            cached_at = datetime.fromisoformat(cached["cached_at"])
            if datetime.now(timezone.utc) - cached_at < self._ttl:
                return cached["observations"]

        try:
            url = "https://api.stlouisfed.org/fred/series/observations"
            params = {
                "series_id": series_id,
                "api_key": self._settings.fred_api_key,
                "file_type": "json",
                "sort_order": "asc",
                "limit": 500,
            }
            with httpx.Client(timeout=15.0) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()

            observations = [
                (obs["date"], float(obs["value"]))
                for obs in data.get("observations", [])
                if obs.get("value") not in (".", "", None)
            ]
            cache_path.write_text(
                json.dumps(
                    {
                        "cached_at": datetime.now(timezone.utc).isoformat(),
                        "observations": observations,
                    }
                )
            )
            return observations
        except Exception as exc:
            logger.warning("fred_fetch_failed", series=series_id, error=str(exc))
            if cache_path.exists():
                cached = json.loads(cache_path.read_text())
                return cached.get("observations", [])
            return []

    @staticmethod
    def _cpi_yoy(observations: list[tuple[str, float]]) -> float | None:
        if len(observations) < 13:
            return None
        current = observations[-1][1]
        year_ago = observations[-13][1]
        if year_ago == 0:
            return None
        return round((current / year_ago - 1) * 100, 2)
