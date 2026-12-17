DOMAIN = "isg"

DEVICE_MANUFACTURER = "Stiebel Eltron"
DEVICE_NAME = "ISG (Local)"
DEVICE_MODEL = "ISG Web"

# Folder under /config that survives updates of the integration
# (persisted pages + unit overrides). Old location was custom_components/isg/.
DATA_DIR = "isg_local"

# Base pages/params (kept so old stuff still works)
PAGES = {
    "4,1,1": {"name": "Warmwasser – Grundeinstellung (Hysterese, Antilegionellen, NE)"},
}

PARAMS = {
    "val60":  { "name": "Hysterese",                 "type": "number", "page": "4,1,1", "unit": "K",   "min": 2,  "max": 10, "step": 0.1, "decimals": 1 },
    "val111": { "name": "Zeitsperre NE",             "type": "number", "page": "4,1,1", "unit": "min", "min": 0,  "max": 360,"step": 1,   "decimals": 0 },
    "val112": { "name": "Temp. Freigabe NE",         "type": "number", "page": "4,1,1", "unit": "°C",  "min": -10,"max": 10, "step": 0.5, "decimals": 1 },
    "val109": { "name": "Intervall Antilegionellen", "type": "number", "page": "4,1,1", "unit": "d",   "min": 1,  "max": 30, "step": 1,   "decimals": 0 },
    "val62":  { "name": "Max Dauer WW-Erzeug.",      "type": "number", "page": "4,1,1", "unit": "h",   "min": 6,  "max": 12, "step": 1,   "decimals": 0 },
    "val110": { "name": "Antilegionellentemperatur", "type": "number", "page": "4,1,1", "unit": "°C",  "min": 10, "max": 65, "step": 0.5, "decimals": 1 },
    "val113": { "name": "NE Stufe WW",               "type": "number", "page": "4,1,1", "unit": "",    "min": 1,  "max": 3,  "step": 1,   "decimals": 0 },
    "val115": { "name": "Maximale Vorlauftemp",      "type": "number", "page": "4,1,1", "unit": "°C",  "min": 10, "max": 75, "step": 0.5, "decimals": 1 },
    "val114": { "name": "WW Pufferbetrieb",          "type": "switch", "page": "4,1,1" },
    "val116": { "name": "WW-ECO",                    "type": "switch", "page": "4,1,1" }
}

# Refresh cadence for scraping
REFRESH_SECONDS = 120

# After this many failed refreshes in a row a repair issue is raised
UNREACHABLE_ISSUE_AFTER = 3

# -------- Auto-discovery settings ----------
AUTO_DISCOVER_ENABLED = True
AUTO_DISCOVER_SPARAMS = [
    "4,1,1",
    "4,2,2",
]
AUTO_DISCOVER_PERSIST = True

# -------- Known ISG settings pages (for the options UI) ----------
KNOWN_PAGES = {
    "4,0,0": "Heizen – Raumtemperaturen HK1",
    "4,0,1": "Heizen – Raumtemperaturen HK2",
    "4,0,2": "Heizen – Heizkurve HK1",
    "4,0,3": "Heizen – Heizkurve HK2",
    "4,0,4": "Heizen – Grundeinstellung (Notheizung, Bivalenz, Sommerbetrieb)",
    "4,0,5": "Heizen – Hysteresen",
    "4,1": "Warmwasser – Solltemperaturen",
    "4,1,1": "Warmwasser – Grundeinstellung (Hysterese, Antilegionellen, NE)",
    "4,2,0": "Lüften – Lüftungsstufen",
    "4,2,1": "Lüften – Lüftungszeiten",
    "4,2,2": "Lüften – Volumenströme",
    "4,3": "Energiemanagement / SG Ready (auch über Modbus steuerbar)",
    "3,6": "Programme – Grundeinstellung",
}

# -------- Read-only info pages ----------
INFO_PAGES = {
    "1,0": "Anlage – Info",
    "1,1": "Wärmepumpe – Info",
}
# Info rows that are enabled by default (everything else is created disabled,
# mostly because the Modbus integration already provides it).
INFO_ENABLED = {
    ("WÄRMEERZEUGER", "HEIZSTUFE"),
    ("PROZESSWERTE", "HEISSGASTEMP."),
    ("PROZESSWERTE", "VERDAMPFERTEMP."),
    ("PROZESSWERTE", "VERFLÜSSIGERTEMP."),
    ("LAUFZEITEN", "VERDICHTER HEIZEN"),
    ("LAUFZEITEN", "VERDICHTER WW"),
    ("LAUFZEITEN", "ELEKTR. NE HEIZEN"),
    ("LAUFZEITEN", "ELEKTR. NE WW"),
}

# -------- Time programs ----------
# page -> (key used in the action, display name, enabled by default)
TIME_PROGRAMS = {
    "3,0": ("heizen_hk1", "Zeitprogramm – Heizen HK1", True),
    "3,0,1": ("heizen_hk2", "Zeitprogramm – Heizen HK2", False),
    "3,1": ("warmwasser", "Zeitprogramm – Warmwasser", True),
    "3,2": ("luefter", "Zeitprogramm – Lüfter", True),
}
PROGRAM_KEYS = {v[0]: page for page, v in TIME_PROGRAMS.items()}
DAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
DAY_KEYS = ["mo", "di", "mi", "do", "fr", "sa", "so"]
SLOT_EMPTY = 128          # value the ISG uses for an unused time window
SLOTS_PER_DAY = 3

# -------- Time program editor (dropdowns) ----------
EDITOR_PROGRAMS = {          # label -> page (only programs that are in use)
    "Warmwasser": "3,1",
    "Heizen HK1": "3,0",
    "Lüfter": "3,2",
}
EDITOR_DAY_CHOICES = {        # label -> weekday indices
    "Montag": [0], "Dienstag": [1], "Mittwoch": [2], "Donnerstag": [3],
    "Freitag": [4], "Samstag": [5], "Sonntag": [6],
    "Montag – Freitag": [0, 1, 2, 3, 4],
    "Samstag – Sonntag": [5, 6],
    "Alle Tage": [0, 1, 2, 3, 4, 5, 6],
}
TIME_OFF = "–"
TIME_OPTIONS = [TIME_OFF] + [f"{q // 4:02d}:{q % 4 * 15:02d}" for q in range(97)]
