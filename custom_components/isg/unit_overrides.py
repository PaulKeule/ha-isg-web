from __future__ import annotations
import json, os
from typing import Dict, Any

def _load_units_sync(path: str) -> Dict[str, str]:
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f) or {}
        # Expect { "val60": "K", "val110": "°C", ... }
        return {str(k): str(v) for k, v in data.items() if isinstance(v, str)}
    except Exception:
        return {}

async def async_load_unit_overrides(hass) -> Dict[str, str]:
    from .storage import units_file
    path = units_file(hass)
    return await hass.async_add_executor_job(_load_units_sync, path)
