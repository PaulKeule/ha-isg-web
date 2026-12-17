from __future__ import annotations
import json, os
from typing import Dict, Tuple

def _merge(a: dict, b: dict) -> dict:
    out = dict(a or {})
    out.update(b or {})
    return out

def _load_pages_from_dir_sync(pages_dir: str) -> tuple[Dict, Dict]:
    pages, params = {}, {}
    if not os.path.isdir(pages_dir):
        return pages, params
    for fn in sorted(os.listdir(pages_dir)):
        if not fn.endswith(".json"):
            continue
        path = os.path.join(pages_dir, fn)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue
        page_key = data.get("page")
        page_name = data.get("name") or (f"?s={page_key}" if page_key else None)
        if page_key and page_name:
            pages[page_key] = {"name": page_name}
        for key, cfg in (data.get("params") or {}).items():
            if isinstance(cfg, dict):
                cfg = dict(cfg)
                cfg["page"] = page_key
                params[key] = cfg
    return pages, params

async def async_build_runtime_catalog(hass, base_pages: dict, base_params: dict) -> tuple[Dict, Dict]:
    from .storage import pages_dir as _pages_dir
    pages_dir = _pages_dir(hass)
    dyn_pages, dyn_params = await hass.async_add_executor_job(_load_pages_from_dir_sync, pages_dir)
    pages = _merge(base_pages, dyn_pages)
    params = _merge(base_params, dyn_params)
    return pages, params
