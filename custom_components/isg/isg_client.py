"""Low-level access to the ISG web UI: fetch pages, parse them, write values."""
from __future__ import annotations

import asyncio
import logging
import re

import aiohttp

_LOGGER = logging.getLogger(__name__)


class ISGConnectionError(Exception):
    """ISG did not answer or answered with an error."""


class ISGClient:
    def __init__(self, host: str, session: aiohttp.ClientSession):
        self._host = host
        self._session = session
        self._timeout = aiohttp.ClientTimeout(total=10)
        # The ISG is a small device: never talk to it in parallel
        self._lock = asyncio.Lock()

    @property
    def host(self) -> str:
        return self._host

    # ----- HTTP -----
    async def fetch_page(self, s_param: str) -> str:
        """GET a page like ?s=4,1,1 and return its HTML. Raises ISGConnectionError."""
        url = f"http://{self._host}/?s={s_param}"
        async with self._lock:
            try:
                async with self._session.get(url, timeout=self._timeout) as resp:
                    if resp.status != 200:
                        raise ISGConnectionError(f"GET {url} -> HTTP {resp.status}")
                    return await resp.text(errors="replace")
            except (aiohttp.ClientError, asyncio.TimeoutError) as err:
                raise ISGConnectionError(f"GET {url} failed: {err}") from err

    async def write(self, items: dict[str, str]) -> None:
        """POST already formatted values {"val60": "5,0", ...} to /save.php."""
        if not items:
            return
        data = "[" + ",".join(
            f'{{"name":"{k}","value":"{v}"}}' for k, v in items.items()
        ) + "]"
        url = f"http://{self._host}/save.php"
        async with self._lock:
            try:
                async with self._session.post(
                    url, data={"data": data}, timeout=self._timeout
                ) as resp:
                    text = await resp.text(errors="replace")
                    if resp.status != 200:
                        _LOGGER.error("ISG write failed %s (%s): %s", url, resp.status, text[:200])
                        raise ISGConnectionError(f"ISG write failed: HTTP {resp.status}")
            except (aiohttp.ClientError, asyncio.TimeoutError) as err:
                raise ISGConnectionError(f"POST {url} failed: {err}") from err

    # ----- formatting -----
    @staticmethod
    def format_value(value, decimals: int = 1) -> str:
        # bool must be checked first: bool is a subclass of int
        if isinstance(value, bool):
            return "1" if value else "0"
        if isinstance(value, float):
            if decimals <= 0:
                return str(int(round(value)))
            return f"{value:.{decimals}f}".replace(".", ",")
        if isinstance(value, int):
            return str(value)
        return str(value)

    # ----- parsing -----
    @staticmethod
    def _norm_text(s: str) -> str:
        s = re.sub(r"<[^>]+>", " ", s)
        s = s.replace("&nbsp;", " ")
        s = re.sub(r"\s+", " ", s).strip()
        return s

    @staticmethod
    def parse_info_tables(html: str) -> dict[tuple[str, str], str]:
        """<table class="info"> blocks -> {(SECTION, LABEL): "value text"}."""
        out: dict[tuple[str, str], str] = {}
        for table_html in re.findall(
            r'<table[^>]*class="info"[^>]*>[\s\S]*?</table>', html, flags=re.I
        ):
            m = re.search(r"<th[^>]*>(.*?)</th>", table_html, flags=re.I | re.S)
            section = ISGClient._norm_text(m.group(1)) if m else ""
            for key_html, val_html in re.findall(
                r'<td[^>]*class="[^"]*\bkey\b[^"]*"[^>]*>(.*?)</td>\s*'
                r'<td[^>]*class="[^"]*\bvalue\b[^"]*"[^>]*>(.*?)</td>',
                table_html,
                flags=re.I | re.S,
            ):
                if "<img" in val_html.lower():
                    continue
                label = ISGClient._norm_text(key_html)
                if not label:
                    continue
                out[(section.upper(), label.upper())] = ISGClient._norm_text(val_html)
        return out

    @staticmethod
    def parse_values(html: str) -> dict[str, str]:
        """Current raw values of a settings page: {"val60": "5,0", "val114": "1", ...}."""
        results: dict[str, str] = {}
        for nm, val, attrs in re.findall(
            r'<input[^>]*type\s*=\s*"radio"[^>]*\bname\s*=\s*"(val\d+)"[^>]*\bvalue\s*=\s*"([^"]+)"([^>]*)>',
            html,
            flags=re.I,
        ):
            if re.search(r'\bchecked(\s*=\s*"checked")?\b', attrs, flags=re.I):
                results[nm] = val
        for name, inner in re.findall(
            r'<select[^>]*\bname\s*=\s*"(val\d+)"[^>]*>(.*?)</select>', html, flags=re.I | re.S
        ):
            m = (
                re.search(r'<option[^>]*\bvalue\s*=\s*"([^"]+)"[^>]*\bselected\b', inner, flags=re.I | re.S)
                or re.search(r'<option[^>]*\bselected\b[^>]*\bvalue\s*=\s*"([^"]+)"', inner, flags=re.I | re.S)
            )
            if m:
                results[name] = m.group(1)
        id_by_idx = dict(re.findall(r"jsvalues\['(\d+)'\]\['id'\]\s*=\s*'(val\d+)'", html, flags=re.I))
        val_by_idx = dict(re.findall(r"jsvalues\['(\d+)'\]\['val'\]\s*=\s*'([^']*)'", html, flags=re.I))
        for idx, val in val_by_idx.items():
            name = id_by_idx.get(idx)
            if name:
                results[name] = val
        return results

    @staticmethod
    def parse_time_program(html: str) -> list[dict]:
        """Time program page -> [{"day": "Montag", "ids": [...3], "values": [q, q, ...]}, ...].

        values are quarter hours (0..96) as start/end pairs.
        """
        out = []
        for m in re.finditer(
            r'<h2 class="curdef"[^>]*>([^<]+)</h2>[\s\S]*?values:\s*\[([^\]]*)\][\s\S]*?ids:\s*\[([^\]]*)\]',
            html,
        ):
            vals = [int(x) for x in re.findall(r"-?\d+", m.group(2))]
            ids = re.findall(r"val\d+", m.group(3))
            out.append({"day": m.group(1).strip(), "ids": ids, "values": vals})
        return out


# ----- helpers for time windows -----
def quarters_to_text(values: list[int]) -> str:
    """[24, 76, 80, 88] -> "06:00-19:00, 20:00-22:00"; [] -> "aus"."""
    def t(q: int) -> str:
        return f"{q // 4:02d}:{q % 4 * 15:02d}"

    pairs = []
    for i in range(0, len(values) - 1, 2):
        a, b = values[i], values[i + 1]
        if a >= 128 or b >= 128:
            continue
        pairs.append(f"{t(a)}-{t(b)}")
    return ", ".join(pairs) if pairs else "aus"


TIME_WINDOWS_PATTERN = (
    r"^\s*(aus|AUS|Aus|)\s*$|^\s*\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}"
    r"(\s*[,;]\s*\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}){0,2}\s*$"
)


def text_to_quarters(text: str, slots: int = 3) -> list[tuple[int, int]]:
    """"06:00-09:00, 12:00-15:00" -> [(24, 36), (48, 60)]. Raises ValueError."""
    text = (text or "").strip()
    if text.lower() in ("", "aus"):
        return []
    pairs = []
    for part in re.split(r"[,;]", text):
        m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*", part)
        if not m:
            raise ValueError(f"'{part.strip()}' ist kein Zeitfenster wie 06:00-19:00")
        h1, m1, h2, m2 = (int(x) for x in m.groups())
        for h, mi in ((h1, m1), (h2, m2)):
            if mi % 15 or mi > 45 or h > 24 or (h == 24 and mi):
                raise ValueError(f"{h:02d}:{mi:02d}: nur volle Viertelstunden zwischen 00:00 und 24:00")
        a, b = h1 * 4 + m1 // 15, h2 * 4 + m2 // 15
        if a >= b:
            raise ValueError(f"'{part.strip()}': Beginn muss vor dem Ende liegen")
        pairs.append((a, b))
    pairs.sort()
    if len(pairs) > slots:
        raise ValueError(f"höchstens {slots} Zeitfenster pro Tag")
    for (a1, b1), (a2, b2) in zip(pairs, pairs[1:]):
        if a2 < b1:
            raise ValueError("Zeitfenster dürfen sich nicht überschneiden")
    return pairs
