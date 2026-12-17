"""Files that must survive integration updates live in /config/isg_local/."""
from __future__ import annotations

import logging
import os
import shutil

from .const import DATA_DIR

_LOGGER = logging.getLogger(__name__)


def data_dir(hass) -> str:
    return hass.config.path(DATA_DIR)


def pages_dir(hass) -> str:
    return os.path.join(data_dir(hass), "pages")


def units_file(hass) -> str:
    return os.path.join(data_dir(hass), "units.json")


def _migrate_sync(component_dir: str, target_dir: str) -> list[str]:
    """Copy pages/*.json and overrides/units.json from the component folder once."""
    copied: list[str] = []
    os.makedirs(os.path.join(target_dir, "pages"), exist_ok=True)
    src_pages = os.path.join(component_dir, "pages")
    if os.path.isdir(src_pages):
        for fn in os.listdir(src_pages):
            if not fn.endswith(".json"):
                continue
            dst = os.path.join(target_dir, "pages", fn)
            if not os.path.exists(dst):
                shutil.copy2(os.path.join(src_pages, fn), dst)
                copied.append(f"pages/{fn}")
    src_units = os.path.join(component_dir, "overrides", "units.json")
    dst_units = os.path.join(target_dir, "units.json")
    if os.path.isfile(src_units) and not os.path.exists(dst_units):
        shutil.copy2(src_units, dst_units)
        copied.append("units.json")
    return copied


async def async_migrate_storage(hass) -> None:
    component_dir = os.path.dirname(__file__)
    copied = await hass.async_add_executor_job(_migrate_sync, component_dir, data_dir(hass))
    if copied:
        _LOGGER.info("ISG: copied %s to %s", ", ".join(copied), data_dir(hass))
