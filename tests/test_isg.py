"""Tests for ISG Local 0.4.0 against recorded pages of the real ISG."""
import os
import re
from datetime import timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.isg.isg_client import ISGClient, ISGConnectionError

HTML_DIR = os.path.join(os.path.dirname(__file__), "html")
ENTRY_ID = "0123456789ABCDEFTESTENTRY01"
HOST = "192.0.2.10"


class FakeISG:
    def __init__(self):
        self.pages = {}
        for fn in os.listdir(HTML_DIR):
            sp = fn[2:-5].replace("_", ",")
            with open(os.path.join(HTML_DIR, fn), encoding="utf-8", errors="replace") as f:
                self.pages[sp] = f.read()
        self.down = False
        self.reject = set()      # val ids the ISG ignores
        self.writes = []
        self.fetches = 0

    async def fetch_page(self, client, sp):
        self.fetches += 1
        if self.down:
            raise ISGConnectionError("timeout")
        if sp not in self.pages:
            raise ISGConnectionError(f"404 {sp}")
        return self.pages[sp]

    async def write(self, client, items):
        if self.down:
            raise ISGConnectionError("timeout")
        self.writes.append(dict(items))
        for k, v in items.items():
            if k in self.reject:
                continue
            for sp, html in self.pages.items():
                new = html
                # numeric jsvalues
                m = re.search(rf"jsvalues\['(\d+)'\]\['id'\]\s*=\s*'{k}'", html)
                if m:
                    idx = m.group(1)
                    new = re.sub(rf"(jsvalues\['{idx}'\]\['val'\]\s*=\s*')[^']*'", lambda mm: mm.group(1) + v + "'", html)
                # radios
                elif re.search(rf'name="{k}"', html) and 'type="radio"' in html:
                    def fix(mm):
                        tag = mm.group(0)
                        tag = re.sub(r'\s*checked="checked"', "", tag)
                        if re.search(rf'value="{re.escape(v)}"', tag):
                            tag = tag[:-1] + ' checked="checked">'
                        return tag
                    new = re.sub(rf'<input[^>]*type="radio"[^>]*name="{k}"[^>]*>', fix, html)
                # time program slots
                elif re.search(rf'ids:\s*\[[^\]]*"{k}"', html):
                    new = self._set_slot(html, k, v)
                self.pages[sp] = new

    @staticmethod
    def _set_slot(html, k, v):
        def fix(mm):
            block = mm.group(0)
            ids = re.findall(r"val\d+", re.search(r"ids:\s*\[([^\]]*)\]", block).group(1))
            vals = [int(x) for x in re.findall(r"-?\d+", re.search(r"values:\s*\[([^\]]*)\]", block).group(1))]
            pairs = [vals[i:i + 2] for i in range(0, len(vals), 2)]
            while len(pairs) < len(ids):
                pairs.append([128, 128])
            a, b = (int(x) for x in v.split(";"))
            pairs[ids.index(k)] = [a, b]
            flat = [x for p in pairs for x in p]
            return re.sub(r"values:\s*\[[^\]]*\]", "values: [" + ",".join(map(str, flat)) + "]", block, count=1)
        def maybe(mm):
            return fix(mm) if f'"{k}"' in mm.group(0) else mm.group(0)
        return re.sub(r'values:\s*\[[^\]]*\](?:(?!values:)[\s\S])*?ids:\s*\[[^\]]*\]', maybe, html)


@pytest.fixture
def isg(monkeypatch):
    fake = FakeISG()
    monkeypatch.setattr(ISGClient, "fetch_page", lambda self, sp: fake.fetch_page(self, sp))
    monkeypatch.setattr(ISGClient, "write", lambda self, items: fake.write(self, items))

    async def no_sleep(*a, **k):
        return None
    monkeypatch.setattr("custom_components.isg.coordinator.asyncio.sleep", no_sleep)
    return fake


def make_entry(pages=None):
    return MockConfigEntry(
        domain="isg",
        entry_id=ENTRY_ID,
        title=f"ISG ({HOST})",
        data={"host": HOST},
        options={
            "auto_discover_enabled": True,
            "auto_discover_persist": True,
            "auto_discover_sparams": pages or ["4,0,0", "4,0,4", "4,1,1", "4,2,2"],
        },
    )


async def setup(hass, entry):
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def eid(hass, domain, uid):
    return er.async_get(hass).async_get_entity_id(domain, "isg", uid)


async def test_setup_existing_ids_and_values(hass: HomeAssistant, isg):
    reg = er.async_get(hass)
    entry = make_entry()
    entry.add_to_hass(hass)
    # entities as they exist today in Thomas' HA
    reg.async_get_or_create("number", "isg", f"isg_{ENTRY_ID}_val113", suggested_object_id="isg_ne_stufe_ww",
                            config_entry=entry, original_name="NE STUFE WW")
    reg.async_get_or_create("switch", "isg", f"isg_{ENTRY_ID}_val116",
                            suggested_object_id="isg_ww_eco", config_entry=entry)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    st = hass.states.get("number.isg_ne_stufe_ww")
    assert st is not None and float(st.state) == 1
    assert st.attributes["friendly_name"].endswith("NE STUFE WW")  # existing name unchanged
    assert reg.async_get("number.isg_ne_stufe_ww").entity_category == "config"

    ww_eco = hass.states.get("switch.isg_ww_eco")
    assert ww_eco.state == "on"

    # new entity gets a readable name and device class
    t = hass.states.get(eid(hass, "number", f"isg_{ENTRY_ID}_val5"))
    assert t.state == "23.0"
    assert t.attributes["unit_of_measurement"] == "°C"
    assert t.attributes["device_class"] == "temperature"
    assert t.attributes["step"] == 0.1
    assert "Raumtemp. Tag" in t.attributes["friendly_name"]

    # K is a difference -> no device class, unit stays K
    h = hass.states.get(eid(hass, "number", f"isg_{ENTRY_ID}_val133"))
    assert h.attributes["unit_of_measurement"] == "K"
    assert "device_class" not in h.attributes

    # 27 settings entities like before
    ents = [e for e in reg.entities.values() if e.platform == "isg" and e.domain in ("number", "switch")]
    assert len(ents) == 27, len(ents)


async def test_info_sensors(hass, isg):
    await setup(hass, make_entry())
    stufe = hass.states.get(eid(hass, "sensor", f"{ENTRY_ID}_info_waermeerzeuger_heizstufe"))
    assert stufe.state == "1"
    hg = hass.states.get(eid(hass, "sensor", f"{ENTRY_ID}_info_prozesswerte_heissgastemp"))
    assert float(hg.state) == 99.6 and hg.attributes["device_class"] == "temperature"
    lz = hass.states.get(eid(hass, "sensor", f"{ENTRY_ID}_info_laufzeiten_elektr_ne_ww"))
    assert lz.state == "682" and lz.attributes["state_class"] == "total_increasing"
    # Modbus duplicates are created but disabled
    reg = er.async_get(hass)
    wm = reg.async_get(eid(hass, "sensor", f"{ENTRY_ID}_info_waermemenge_wm_heizen_summe"))
    assert wm.disabled_by is not None


async def test_time_program_text(hass, isg):
    await setup(hass, make_entry())
    mo = eid(hass, "text", f"isg_{ENTRY_ID}_prog_warmwasser_0")
    do = eid(hass, "text", f"isg_{ENTRY_ID}_prog_warmwasser_3")
    assert hass.states.get(mo).state == "06:00-19:00"
    assert hass.states.get(do).state == "06:15-20:00"
    assert hass.states.get(eid(hass, "text", f"isg_{ENTRY_ID}_prog_heizen_hk1_0")).state == "09:00-18:00"
    # HK2 disabled by default
    assert er.async_get(hass).async_get(eid(hass, "text", f"isg_{ENTRY_ID}_prog_heizen_hk2_0")).disabled_by

    await hass.services.async_call("text", "set_value", {"entity_id": mo, "value": "06:00-09:00, 12:00-15:00"}, blocking=True)
    assert isg.writes[-1] == {"val298": "24;36", "val299": "48;60", "val300": "128;128"}
    assert hass.states.get(mo).state == "06:00-09:00, 12:00-15:00"

    with pytest.raises((ServiceValidationError, ValueError)):
        await hass.services.async_call("text", "set_value", {"entity_id": mo, "value": "06:10-07:00"}, blocking=True)
    with pytest.raises((ServiceValidationError, ValueError)):
        await hass.services.async_call("text", "set_value", {"entity_id": mo, "value": "09:00-07:00"}, blocking=True)

    await hass.services.async_call("text", "set_value", {"entity_id": mo, "value": "aus"}, blocking=True)
    assert hass.states.get(mo).state == "aus"


async def test_service_set_time_program(hass, isg):
    await setup(hass, make_entry())
    await hass.services.async_call(
        "isg", "set_time_program",
        {"program": "warmwasser", "days": ["sa", "so"], "windows": "11:00-15:00"}, blocking=True,
    )
    assert hass.states.get(eid(hass, "text", f"isg_{ENTRY_ID}_prog_warmwasser_5")).state == "11:00-15:00"
    assert hass.states.get(eid(hass, "text", f"isg_{ENTRY_ID}_prog_warmwasser_6")).state == "11:00-15:00"
    assert hass.states.get(eid(hass, "text", f"isg_{ENTRY_ID}_prog_warmwasser_4")).state == "06:00-19:00"


async def test_write_number_switch_and_verify(hass, isg):
    await setup(hass, make_entry(["4,0,0", "4,0,4", "4,1,1", "4,2,2", "4,0,2"]))
    t = eid(hass, "number", f"isg_{ENTRY_ID}_val5")
    await hass.services.async_call("number", "set_value", {"entity_id": t, "value": 20.5}, blocking=True)
    assert isg.writes[-1] == {"val5": "20,5"}
    assert hass.states.get(t).state == "20.5"

    # Steigung needs 2 decimals
    st = eid(hass, "number", f"isg_{ENTRY_ID}_val35")
    await hass.services.async_call("number", "set_value", {"entity_id": st, "value": 0.25}, blocking=True)
    assert isg.writes[-1] == {"val35": "0,25"}

    sw = eid(hass, "switch", f"isg_{ENTRY_ID}_val116")
    await hass.services.async_call("switch", "turn_off", {"entity_id": sw}, blocking=True)
    assert isg.writes[-1] == {"val116": "0"}
    assert hass.states.get(sw).state == "off"

    # ISG ignores the value -> error, state shows real value
    isg.reject.add("val7")
    n = eid(hass, "number", f"isg_{ENTRY_ID}_val7")
    with pytest.raises(HomeAssistantError, match="nicht übernommen"):
        await hass.services.async_call("number", "set_value", {"entity_id": n, "value": 16.0}, blocking=True)
    assert hass.states.get(n).state == "15.0"


async def test_unavailable_and_repair_issue(hass, isg):
    await setup(hass, make_entry())
    t = eid(hass, "number", f"isg_{ENTRY_ID}_val5")
    isg.down = True
    issues = ir.async_get(hass)
    now = dt_util.utcnow()
    for i in range(1, 4):
        async_fire_time_changed(hass, now + timedelta(seconds=121 * i))
        await hass.async_block_till_done()
    assert hass.states.get(t).state == "unavailable"
    assert issues.async_get_issue("isg", f"unreachable_{ENTRY_ID}") is not None
    isg.down = False
    async_fire_time_changed(hass, now + timedelta(seconds=121 * 5))
    await hass.async_block_till_done()
    assert hass.states.get(t).state == "23.0"
    assert issues.async_get_issue("isg", f"unreachable_{ENTRY_ID}") is None


async def test_setup_retry_when_down(hass, isg):
    isg.down = True
    entry = make_entry()
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state.name == "SETUP_RETRY"


async def test_options_flow_and_deselect(hass, isg):
    entry = make_entry()
    await setup(hass, entry)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "form"
    schema_keys = [str(k) for k in result["data_schema"].schema]
    assert "pages" in schema_keys
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"pages": ["4,1,1", "4,1", "4,0,2"], "extra_pages": "", "auto_discover_enabled": True, "auto_discover_persist": True},
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.options["auto_discover_sparams"] == ["4,1,1", "4,1", "4,0,2"]
    # new page 4,1 is there, deselected 4,0,0 is gone
    assert hass.states.get(eid(hass, "number", f"isg_{ENTRY_ID}_val17")).state == "44.0"
    gone = hass.states.get(eid(hass, "number", f"isg_{ENTRY_ID}_val5"))
    assert gone is None or gone.state == "unavailable"


async def test_storage_location_and_diagnostics(hass, isg):
    entry = make_entry()
    await setup(hass, entry)
    assert os.path.isfile(hass.config.path("isg_local/pages/4_1_1.json"))
    from custom_components.isg.diagnostics import async_get_config_entry_diagnostics
    d = await async_get_config_entry_diagnostics(hass, entry)
    assert "4,1,1" in d["raw_html"] and d["values"]["val113"] == 1


def ed(hass, key, domain="select"):
    return eid(hass, domain, f"isg_{ENTRY_ID}_editor_{key}")


async def test_editor_dropdowns(hass, isg):
    await setup(hass, make_entry())
    assert hass.states.get(ed(hass, "program")).state == "Warmwasser"
    assert hass.states.get(ed(hass, "day")).state == "Montag"
    assert hass.states.get(ed(hass, "w1_von")).state == "06:00"
    assert hass.states.get(ed(hass, "w1_bis")).state == "19:00"
    assert hass.states.get(ed(hass, "w2_von")).state == "–"
    assert len(hass.states.get(ed(hass, "w1_von")).attributes["options"]) == 98

    # group with a differing day
    await hass.services.async_call("select", "select_option", {"entity_id": ed(hass, "day"), "option": "Montag – Freitag"}, blocking=True)
    assert hass.states.get(ed(hass, "day")).attributes["abweichende_tage"] == ["Donnerstag"]

    # other program loads its times
    await hass.services.async_call("select", "select_option", {"entity_id": ed(hass, "program"), "option": "Lüfter"}, blocking=True)
    await hass.services.async_call("select", "select_option", {"entity_id": ed(hass, "day"), "option": "Montag"}, blocking=True)
    assert hass.states.get(ed(hass, "w1_von")).state == "00:30"
    assert hass.states.get(ed(hass, "w1_bis")).state == "24:00"

    # edit WW Mo-Fr: 05:00-08:00 and 12:00-14:00
    await hass.services.async_call("select", "select_option", {"entity_id": ed(hass, "program"), "option": "Warmwasser"}, blocking=True)
    await hass.services.async_call("select", "select_option", {"entity_id": ed(hass, "day"), "option": "Montag – Freitag"}, blocking=True)
    for k, v in (("w1_von", "05:00"), ("w1_bis", "08:00"), ("w2_von", "12:00"), ("w2_bis", "14:00")):
        await hass.services.async_call("select", "select_option", {"entity_id": ed(hass, k), "option": v}, blocking=True)

    # a refresh while editing must not overwrite the dropdowns
    coordinator = hass.data["isg"][ENTRY_ID]["coordinator"]
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(ed(hass, "w1_von")).state == "05:00"

    await hass.services.async_call("button", "press", {"entity_id": ed(hass, "apply", "button")}, blocking=True)
    for i in range(5):
        assert hass.states.get(eid(hass, "text", f"isg_{ENTRY_ID}_prog_warmwasser_{i}")).state == "05:00-08:00, 12:00-14:00"
    assert hass.states.get(eid(hass, "text", f"isg_{ENTRY_ID}_prog_warmwasser_5")).state == "06:00-19:00"
    assert hass.states.get(ed(hass, "day")).attributes["abweichende_tage"] == []

    # incomplete window -> clear error, nothing written
    n = len(isg.writes)
    await hass.services.async_call("select", "select_option", {"entity_id": ed(hass, "w3_von"), "option": "20:00"}, blocking=True)
    with pytest.raises(ServiceValidationError, match="Fenster 3"):
        await hass.services.async_call("button", "press", {"entity_id": ed(hass, "apply", "button")}, blocking=True)
    # end before start
    await hass.services.async_call("select", "select_option", {"entity_id": ed(hass, "w3_bis"), "option": "19:00"}, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call("button", "press", {"entity_id": ed(hass, "apply", "button")}, blocking=True)
    assert len(isg.writes) == n

    # all off
    await hass.services.async_call("select", "select_option", {"entity_id": ed(hass, "day"), "option": "Sonntag"}, blocking=True)
    for k in ("w1_von", "w1_bis"):
        await hass.services.async_call("select", "select_option", {"entity_id": ed(hass, k), "option": "–"}, blocking=True)
    await hass.services.async_call("button", "press", {"entity_id": ed(hass, "apply", "button")}, blocking=True)
    assert hass.states.get(eid(hass, "text", f"isg_{ENTRY_ID}_prog_warmwasser_6")).state == "aus"


async def test_config_flow(hass, isg):
    result = await hass.config_entries.flow.async_init("isg", context={"source": "user"})
    assert result["type"] == "form"
    isg.down = True
    result2 = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": "192.0.2.10"})
    assert result2["errors"] == {"base": "cannot_connect"}
    isg.down = False
    isg.pages["1,0"] = "<html>kein ISG</html>"
    result3 = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": "192.0.2.10"})
    assert result3["errors"] == {"base": "not_isg"}
    with open(os.path.join(HTML_DIR, "p_1_0.html"), encoding="utf-8", errors="replace") as f:
        isg.pages["1,0"] = f.read()
    result4 = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": "192.0.2.10"})
    assert result4["type"] == "create_entry" and result4["data"] == {"host": "192.0.2.10"}
    await hass.async_block_till_done()
    again = await hass.config_entries.flow.async_init("isg", context={"source": "user"})
    again2 = await hass.config_entries.flow.async_configure(again["flow_id"], {"host": "192.0.2.10"})
    assert again2["type"] == "abort" and again2["reason"] == "already_configured"
