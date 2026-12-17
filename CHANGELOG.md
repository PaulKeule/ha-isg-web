# Changelog

All notable changes to this project will be documented in this file.

---
## [v0.6.0] - 2026-12-17
### Changed
- Published as "ISG Web – Stiebel Eltron & Tecalor" (repository `ha-isg-web`), MIT license, HACS support
- Repository layout `custom_components/isg/`; domain stays `isg` (existing installations keep working)
- Setup checks that an ISG web UI answers at the address and refuses duplicate entries
- No device-specific seed pages / unit overrides shipped anymore (pages are read from the ISG)

### Fixed
- Day selector always provides the attribute `abweichende_tage` (empty list if none), so dashboards and Spook do not report a missing attribute (0.5.1)

## [v0.5.0] - 2026-12-17
### Added
- Time program editor with dropdowns (device "ISG – Zeitprogramm-Editor"): Programm, Tag (incl. Mo–Fr, Sa–So, Alle Tage), 3 windows von/bis in 15-minute steps, button "Übernehmen" (writes + verifies)
- Day groups show differing days as attribute "abweichende_tage"
- Editor reloads from the ISG on every refresh unless there are unsaved changes

## [v0.4.0] - 2026-12-17
### Added
- Time programs (Heizen HK1/HK2, Warmwasser, Lüfter) as one text entity per weekday, e.g. "06:00-09:00, 12:00-15:00" or "aus" (HK2 disabled by default)
- Action `isg.set_time_program` (program, weekdays, windows) for automations
- Info sensors from pages 1,0 and 1,1: Heizstufe, Heißgas/Verdampfer/Verflüssiger temperature, runtimes (compressor, NE); Modbus duplicates created disabled
- Diagnostics download incl. raw ISG pages
- Repair issue "ISG nicht erreichbar" after 3 failed refreshes (removed automatically)

### Changed
- DataUpdateCoordinator: entities become unavailable when the ISG does not answer (no more stale values); setup retries when the ISG is down
- Every write is verified by reading the page again; an error is shown if the ISG did not take the value
- Stored pages and unit overrides moved to /config/isg_local/ (survive updates; migrated automatically)
- Settings entities in category "Konfiguration"; device classes for °C, durations and m³/h (not for K)
- Readable names for new entities ("Raumtemp. Tag"); existing entities keep name and entity ID
- Shorter default device names ("ISG – Heizen – Heizkurve HK1")
- Deselected pages are removed after saving the options
- Uses HA's shared HTTP session; no parallel requests to the ISG
- Decimals follow the step (Heizkurve Steigung 0,01)

## [v0.3.2] - 2026-12-17
### Fixed
- Switch writes sent "True"/"False" instead of "1"/"0" (bool checked after int)
- Unit detection: read the ISG unit cell instead of loose substring scan (no more "h" for RAUMTEMP. NACHT, "Pa" for ZEITSPERRE NE)
- Step for autodiscovered numbers taken from the ISG +/- buttons (0.1 / 0.5 settable again)
- Base params keep their entity type after autodiscovery (WW-ECO stays a switch)

### Changed
- Options dialog: pages are chosen from a checkbox list with readable names instead of typing codes; free field for additional codes stays (now also accepts 2-part codes like 4,1)
- Readable default page/device names (e.g. "Heizen – Heizkurve HK1" instead of "Page_4,0,2")
- German and English translations for config and options dialogs

## [v0.3.1] - 2026-02-03
### Added + Fixed
- Fix thread-safety: schedule state updates on event loop (avoids async_write_ha_state thread violation)
- Improve table parsing for key/value rows with additional CSS classes
- Add page 1,0 scrape + sensor “Heizstufe”


## [v0.3.0] - 2025-09-05
### ✨ Added
- Autodiscovery of ISG pages (`?s=A,B,C`) with JSON persistence under `pages/`
- Options Flow (UI) to enable/disable autodiscovery and adjust settings from HA
- Unit overrides via `overrides/units.json` for correcting or forcing entity units

### 🛠 Changed
- Improved unit inference (title scanning, block parsing)
- Refactored integration to use async-safe file I/O and entity updates
- Structured runtime data into dedicated folders: `pages/`, `tools/`, `overrides/`

### 🔙 Rollback
- Previous stable release: **[v0.2.1]**

---

## [v0.2.1] - 2025-09-05
### 🔧 Fixed
- Async thread-safety issues (blocking I/O and entity state updates)
- More reliable startup by avoiding blocking calls in event loop

---

## [v0.2.0] - 2025-09-04
### ✨ Added
- Switch entities for ISG toggles
- Number entities with min/max/step and device class support
- Warmwasser_Grundeinstellungen device grouping

---

## [v0.1.0] - 2025-09-04
### 🚀 Initial Release
- Basic local ISG integration for Home Assistant
- Manual scraping + POST-based value writing via `/save.php`
- Initial support for warm water configuration page
