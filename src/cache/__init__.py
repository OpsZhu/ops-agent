"""Diagnosis Cache - Reuse recent results for same alert type."""

import time
from typing import Dict, Any, Optional, Tuple
from threading import Lock

from src.utils.logger import get_logger


class DiagnosisCache:
    """In-memory cache for diagnosis results, keyed by alert type."""

    def __init__(self, ttl_seconds: int = 300):
        self._cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}
        self._ttl = ttl_seconds
        self._lock = Lock()
        self.logger = get_logger()

    def get(self, alert_type: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            if alert_type in self._cache:
                timestamp, result = self._cache[alert_type]
                if time.time() - timestamp < self._ttl:
                    self.logger.info(f"Cache hit for alert_type={alert_type}")
                    return result
                else:
                    del self._cache[alert_type]
                    self.logger.info(f"Cache expired for alert_type={alert_type}")
        return None

    def set(self, alert_type: str, result: Dict[str, Any]) -> None:
        with self._lock:
            self._cache[alert_type] = (time.time(), result)
            self.logger.info(f"Cached result for alert_type={alert_type}")

    def invalidate(self, alert_type: Optional[str] = None) -> None:
        with self._lock:
            if alert_type:
                self._cache.pop(alert_type, None)
                self.logger.info(f"Cache invalidated for alert_type={alert_type}")
            else:
                self._cache.clear()
                self.logger.info("All cache invalidated")

    def get_stats(self) -> Dict[str, Any]:
        with self._lock:
            entries = {}
            for key, (ts, _) in self._cache.items():
                age = time.time() - ts
                entries[key] = {"age_seconds": round(age, 1), "expired": age > self._ttl}
            return {
                "total_entries": len(self._cache),
                "ttl_seconds": self._ttl,
                "entries": entries
            }
