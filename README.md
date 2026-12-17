# ISG Web – Stiebel Eltron & Tecalor

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories)
[![Validate](https://github.com/PaulKeule/ha-isg-web/actions/workflows/validate.yml/badge.svg)](https://github.com/PaulKeule/ha-isg-web/actions/workflows/validate.yml)

🇩🇪 [Deutsche Anleitung](README.de.md)

Home Assistant integration that talks to the **web interface of the Stiebel Eltron / Tecalor ISG**
(Internet Service Gateway) – locally, without cloud and without Modbus.

It complements the Modbus based integration
[Stiebel Eltron ISG](https://github.com/pail23/stiebel_eltron_isg_component): Modbus covers temperatures,
energy counters and operating modes; this integration adds what is **only available in the web UI**:

| Feature | Entities |
|---|---|
| Settings pages (heating curve, hystereses, hot water, emergency heater, ventilation …) | `number`, `switch` |
| Time programs heating / hot water / fan, one field per weekday | `text` |
| **Time program editor** with dropdowns (program, day or day group, 3 windows, 15‑minute steps) | `select`, `button` |
| Process values: hot gas, evaporator, condenser temperature, heating stage | `sensor` |
| Runtimes compressor / emergency heater | `sensor` (statistics) |
| Action `isg.set_time_program` for automations | – |

Every write is **read back** from the ISG; if the ISG does not take a value you get an error instead of a
wrong state. If the ISG is unreachable the entities become unavailable and a repair notice appears.

> ⚠️ **Disclaimer** – this integration changes settings of your heat pump. Use at your own risk.
> Only change values you understand; wrong settings can raise energy costs or reduce comfort.

## Tested with

- Tecalor THD 400 AL with ISG web (software v12.2.1)
- Home Assistant 2026.2 – 2026.12

Other Stiebel Eltron / Tecalor heat pumps use the same ISG web UI, but the **available pages differ by
model**. The settings pages are discovered automatically; please open an issue with a
[diagnostics download](#diagnostics) if something is missing or wrong on your model.

The UI texts of the editor and the page names are currently **German**.

## Installation

### HACS / Marketplace (recommended)

1. HACS (Marketplace) → ⋮ → *Custom repositories* → URL `https://github.com/PaulKeule/ha-isg-web`, type *Integration*
2. Install **ISG Web – Stiebel Eltron & Tecalor**, restart Home Assistant
3. *Settings → Devices & services → Add integration →* **ISG Web**, enter the IP address of your ISG

### Manual

Copy `custom_components/isg/` to `/config/custom_components/isg/` and restart Home Assistant.

## Configuration

*Settings → Devices & services → ISG Web → Configure*: tick the ISG settings pages you want in Home
Assistant (e.g. *Heizen – Heizkurve HK1*). Each page becomes a device. Info values and time programs are
always included.

Stored page definitions and optional unit overrides live in `/config/isg_local/`
(`pages/*.json`, `units.json` like `{"val60": "K"}`); they survive updates.

## Time programs

**Editor (dashboard friendly):** device *ISG – Zeitprogramm-Editor*

```yaml
type: entities
entities:
  - select.programm_isg_zeitprogramm_editor     # Warmwasser / Heizen HK1 / Lüfter
  - select.tag_isg_zeitprogramm_editor          # Montag … Sonntag, Mo–Fr, Sa–So, Alle Tage
  - select.fenster_1_von_isg_zeitprogramm_editor
  - select.fenster_1_bis_isg_zeitprogramm_editor
  - select.fenster_2_von_isg_zeitprogramm_editor
  - select.fenster_2_bis_isg_zeitprogramm_editor
  - select.fenster_3_von_isg_zeitprogramm_editor
  - select.fenster_3_bis_isg_zeitprogramm_editor
  - button.ubernehmen_isg_zeitprogramm_editor   # write to the ISG
```

(Entity IDs depend on your Home Assistant naming settings.)

**Automations:**

```yaml
action: isg.set_time_program
data:
  program: warmwasser        # heizen_hk1 | heizen_hk2 | warmwasser | luefter
  days: [sa, so]             # mo di mi do fr sa so
  windows: "11:00-15:00"     # up to 3 windows, quarter hours, or "aus"
```

Please don't rewrite time programs every few minutes – the ISG stores them permanently.

## Diagnostics

*Settings → Devices & services → ISG Web → ⋮ → Download diagnostics* contains the parsed values and the
raw ISG pages. Attach it to issues.

## Notes

- Polling every 2 minutes, one request at a time (the ISG is a small device).
- The ISG web UI has no login by default – anybody in your network can change settings. Consider
  protecting it in the ISG menu *Sicherheit*. (Login support is not implemented yet.)
- Not affiliated with Stiebel Eltron or Tecalor. Brand names belong to their owners.

## Credits

Originally written by [Uhae](https://github.com/Uhae) as `ha_isg_local`; maintained by [PaulKeule](https://github.com/PaulKeule).

## License

[MIT](LICENSE)
