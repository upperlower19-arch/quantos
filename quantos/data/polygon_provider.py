"""Polygon.io equity market data provider."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import numpy as np
import pandas as pd
import structlog

from quantos.config import Settings, get_settings
from quantos.core.exceptions import CapabilityUnavailableError

logger = structlog.get_logger()

POLYGON_BASE = "https://api.polygon.io"


class PolygonProvider:
    """Fetch equity OHLCV from Polygon.io REST API with disk cache."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._cache_dir = Path(self._settings.data_cache_dir) / "polygon"
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._ttl = timedelta(hours=1)

    @property
    def available(self) -> bool:
        return self._settings.has_polygon

    def get_daily_bars(self, symbol: str, days: int = 400) -> pd.DataFrame:
        if not self.available:
            raise CapabilityUnavailableError(
                "Polygon not configured. Set QUANTOS_POLYGON_ENABLED=true and POLYGON_API_KEY."
            )

        cache_path = self._cache_dir / f"{symbol}_daily.json"
        if self._is_cache_valid(cache_path):
            return self._load_cache(cache_path)

        end = datetime.now(timezone.utc).date()
        start = end - timedelta(days=days)
        url = (
            f"{POLYGON_BASE}/v2/aggs/ticker/{symbol}/range/1/day"
            f"/{start.isoformat()}/{end.isoformat()}"
        )
        params = {
            "apiKey": self._settings.polygon_api_key,
            "adjusted": "true",
            "sort": "asc",
            "limit": 50000,
        }

        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:200] if exc.response else str(exc)
            raise CapabilityUnavailableError(
                f"Polygon API error for {symbol}: HTTP {exc.response.status_code} — {detail}"
            ) from exc
        except Exception as exc:
            raise CapabilityUnavailableError(f"Polygon fetch failed for {symbol}: {exc}") from exc

        status = data.get("status", "")
        if status not in ("OK", "DELAYED"):
            message = data.get("error", data.get("message", status))
            raise CapabilityUnavailableError(f"Polygon returned status={status}: {message}")

        results = data.get("results") or []
        if not results:
            raise CapabilityUnavailableError(f"Polygon returned no bars for {symbol}")

        df = self._results_to_dataframe(results)
        self._save_cache(cache_path, df)
        logger.info("polygon_fetch_ok", symbol=symbol, bars=len(df))
        return df

    def _results_to_dataframe(self, results: list[dict]) -> pd.DataFrame:
        rows = []
        for bar in results:
            ts = datetime.fromtimestamp(bar["t"] / 1000, tz=timezone.utc)
            rows.append(
                {
                    "Date": ts.replace(tzinfo=None),
                    "Open": bar["o"],
                    "High": bar["h"],
                    "Low": bar["l"],
                    "Close": bar["c"],
                    "Volume": bar["v"],
                }
            )
        df = pd.DataFrame(rows).set_index("Date").sort_index()
        return df

    def _is_cache_valid(self, path: Path) -> bool:
        if not path.exists():
            return False
        try:
            cached = json.loads(path.read_text())
            cached_at = datetime.fromisoformat(cached["cached_at"])
            return datetime.now(timezone.utc) - cached_at < self._ttl
        except Exception:
            return False

    def _load_cache(self, path: Path) -> pd.DataFrame:
        cached = json.loads(path.read_text())
        df = pd.DataFrame(cached["rows"])
        df["Date"] = pd.to_datetime(df["Date"])
        return df.set_index("Date").sort_index()

    def _save_cache(self, path: Path, df: pd.DataFrame) -> None:
        out = df.reset_index()
        out["Date"] = out["Date"].astype(str)
        path.write_text(
            json.dumps(
                {
                    "cached_at": datetime.now(timezone.utc).isoformat(),
                    "rows": out.to_dict(orient="records"),
                }
            )
        )

    def verify_api_key(self) -> tuple[bool, str]:
        """Quick connectivity check for system status."""
        if not self.available:
            return False, "Polygon not configured"
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(
                    f"{POLYGON_BASE}/v2/aggs/ticker/SPY/prev",
                    params={"apiKey": self._settings.polygon_api_key},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    if data.get("results"):
                        return True, "Polygon API key valid"
                    return False, f"Polygon unexpected response: {data.get('status')}"
                return False, f"Polygon HTTP {resp.status_code}: {resp.text[:120]}"
        except Exception as exc:
            return False, f"Polygon unreachable: {exc}"
