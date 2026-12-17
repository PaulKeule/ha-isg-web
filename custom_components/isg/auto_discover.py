from __future__ import annotations
import re, json, os, logging
from typing import Dict, Tuple

_LOGGER = logging.getLogger(__name__)

# Common units we see on ISG pages
UNIT_TOKENS = [
    "°C","K","%","bar","mbar","Pa","kPa","MPa",
    "min","h","d",
    "W","kW",
    "m³/h","m3/h","l/min","L/min","rpm","°"
]

def _num(x):
    try: return float(str(x).replace(",", "."))
    except: return None

def _extract_blocks(html: str) -> Dict[str, str]:
    """
    Map 'val123' -> HTML of its <div id="calval123">…</div> block (non-greedy).
    """
    blocks: Dict[str,str] = {}
    # crude but effective: match from div id="calvalXXX" up to the next "calval" or end
    for m in re.finditer(r'(<div[^>]*id="cal(val\d+)"[^>]*>)([\s\S]*?)(?=<div[^>]*id="calval\d+"|</body>|</html>)', html, flags=re.I):
        vid = m.group(2)  # val123
        blocks[vid] = m.group(0)
    return blocks

def _unit_from_title(title: str) -> str | None:
    t = title.strip()
    # Only explicit "(unit)" or "[unit]" in the title. No loose token scan:
    # "h" would match "NACHT", "Pa" would match any word etc.
    m = re.search(r"\(([^)]+)\)", t)
    if m:
        return m.group(1).strip()
    m = re.search(r"\[([^\]]+)\]", t)
    if m:
        return m.group(1).strip()
    return None

# ISG shows the unit in its own cell: <div class="values span-1 append-1">°C</div>
_UNIT_CELL_RE = re.compile(r'<div[^>]*class="values span-1[^"]*"[^>]*>\s*([^<]*?)\s*</div>', re.I)
_UNIT_MAP = {"Kmin": "K·min", "m3/h": "m³/h"}

def _unit_from_block(block_html: str) -> str | None:
    m = _UNIT_CELL_RE.search(block_html or "")
    if m:
        u = m.group(1).replace("&nbsp;", " ").strip()
        return _UNIT_MAP.get(u, u) or None
    # fallback: explicit class="unit"
    m = re.search(r'class\s*=\s*["\']unit["\'][^>]*>\s*([^<\s][^<]*?)\s*<', block_html or "", flags=re.I)
    if m:
        return m.group(1).strip()
    return None

def _step_from_block(vid: str, block_html: str) -> float | None:
    # change('val5','+',10,30,'0.1',true)
    m = re.search(rf"change\('{vid}','\+',[^,]*,[^,]*,'([^']+)'", block_html or "")
    return _num(m.group(1)) if m else None

def parse_page(html: str, sparam: str, fallback_name: str | None = None) -> Tuple[dict, dict]:
    m = re.search(r'<h2[^>]*class="sub_title"[^>]*>(.*?)</h2>', html, flags=re.I|re.S)
    if m:
        page_name = m.group(1).strip().replace(" ", "_")
    else:
        from .const import KNOWN_PAGES
        page_name = fallback_name or KNOWN_PAGES.get(sparam) or f"Page_{sparam}"

    # Build block map for per-control scans
    blocks = _extract_blocks(html)

    titles: Dict[str,str] = {}
    for vid, title in re.findall(r'id="cal(val\d+)"[\s\S]*?<h3[^>]*class="title"[^>]*>(.*?)</h3>', html, flags=re.I):
        titles[vid] = re.sub(r'\s+',' ', title.strip())

    id_by_idx  = dict(re.findall(r"jsvalues\['(\d+)'\]\['id'\]\s*=\s*'(val\d+)'", html, flags=re.I))
    val_by_idx = dict(re.findall(r"jsvalues\['(\d+)'\]\['val'\]\s*=\s*'([^']*)'",    html, flags=re.I))

    vs = {}
    for vid, key, val in re.findall(r"valSettings\['(val\d+)'\]\['(type|min|max|step|decimals)'\]\s*=\s*'([^']*)'", html, flags=re.I):
        vs.setdefault(vid, {})[key.lower()] = val

    radios = {}
    for name, value, attrs in re.findall(r'<input[^>]*type\s*=\s*"radio"[^>]*\bname\s*=\s*"(val\d+)"[^>]*\bvalue\s*=\s*"([^"]+)"([^>]*)>', html, flags=re.I):
        if re.search(r'\bchecked(\s*=\s*"checked")?\b', attrs, flags=re.I):
            radios[name] = value

    params: Dict[str, dict] = {}

    for idx, v in val_by_idx.items():
        vid = id_by_idx.get(idx)
        if not vid: continue
        cfg = params.setdefault(vid, {})
        title = titles.get(vid, vid)
        cfg["name"] = title
        cfg["type"] = "number"
        s = vs.get(vid, {})

        decimals = 1 if s.get("type","").lower()=="float" else 0
        st = s.get("step")
        if not st:
            bst = _step_from_block(vid, blocks.get(vid, ""))
            if bst:
                st = str(bst)
        if st:
            try:
                stf = float(st.replace(",", "."))
                cfg["step"] = stf
                # decimals must cover the step (e.g. Steigung 0.01 -> 2 decimals)
                sp = f"{stf:.10f}".rstrip("0").split(".")
                if len(sp) == 2 and sp[1]:
                    decimals = max(decimals, len(sp[1]))
            except: pass
        cfg["decimals"] = decimals
        mn = _num(s.get("min"))
        mx = _num(s.get("max"))
        if mn is not None: cfg["min"] = mn if decimals else int(mn)
        if mx is not None: cfg["max"] = mx if decimals else int(mx)

        # improved unit detection
        unit = _unit_from_block(blocks.get(vid, "")) or _unit_from_title(title) or ""
        cfg["unit"] = unit

    for vid, v in radios.items():
        cfg = params.setdefault(vid, {})
        title = titles.get(vid, vid)
        cfg["name"] = title
        vals = re.findall(rf'<input[^>]*type\s*=\s*"radio"[^>]*\bname\s*=\s*"{vid}"[^>]*\bvalue\s*=\s*"([^"]+)"', html, flags=re.I)
        is_bool = set(vals).issubset({"0","1"}) and len(set(vals))<=2
        if is_bool:
            cfg["type"] = "switch"
        else:
            cfg["type"] = cfg.get("type") or "number"
            cfg.setdefault("min", 0)
            try:
                cfg["max"] = max(int(x) for x in vals if x.isdigit())
            except:
                cfg["max"] = 2
            cfg.setdefault("step", 1)
            cfg.setdefault("decimals", 0)
            # unit from title/block if available, else empty
            unit = _unit_from_block(blocks.get(vid, "")) or _unit_from_title(title) or ""
            cfg.setdefault("unit", unit)

    for vid, cfg in params.items():
        cfg["page"] = sparam

    page_meta = {"name": page_name}
    return page_meta, params

async def async_autodiscover_pages(hass, client, sparams: list[str], persist: bool = True):
    """Fetch and parse settings pages. Pages that fail are skipped (persisted copy is used)."""
    from .storage import pages_dir

    pages: Dict[str, dict] = {}
    params: Dict[str, dict] = {}

    def _write(path: str, data: dict):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    for sp in sparams or []:
        try:
            html = await client.fetch_page(sp)
        except Exception as e:  # noqa: BLE001
            # ISG probably down: don't wait for every page, use the stored copies
            _LOGGER.warning("ISG autodiscover: %s not readable (%s), using stored pages", sp, e)
            break
        try:
            page_meta, prms = parse_page(html, sp, None)
        except Exception as e:  # noqa: BLE001
            _LOGGER.exception("ISG autodiscover: parse error on %s: %s", sp, e)
            continue
        if not prms:
            _LOGGER.warning("ISG autodiscover: no values found on page %s", sp)
            continue
        pages[sp] = page_meta
        params.update(prms)
        if persist:
            out = {"page": sp, "name": page_meta["name"], "params": prms}
            path = os.path.join(pages_dir(hass), f"{sp.replace(',', '_')}.json")
            await hass.async_add_executor_job(_write, path, out)

    return pages, params
