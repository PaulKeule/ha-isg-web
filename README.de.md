# ISG Web – Stiebel Eltron & Tecalor

🇬🇧 [English README](README.md)

Home-Assistant-Integration für die **Weboberfläche des Stiebel-Eltron-/Tecalor-ISG** (Internet Service
Gateway) – lokal, ohne Cloud und ohne Modbus.

Sie ergänzt die Modbus-Integration
[Stiebel Eltron ISG](https://github.com/pail23/stiebel_eltron_isg_component): Modbus liefert Temperaturen,
Energiezähler und Betriebsarten; diese Integration bringt, was **nur in der Weboberfläche** steht:

| Funktion | Entitäten |
|---|---|
| Einstellungsseiten (Heizkurve, Hysteresen, Warmwasser, Notheizung, Lüftung …) | `number`, `switch` |
| Zeitprogramme Heizen / Warmwasser / Lüfter, ein Feld je Wochentag | `text` |
| **Zeitprogramm-Editor** mit Dropdowns (Programm, Tag oder Tagesgruppe, 3 Fenster, 15-Minuten-Schritte) | `select`, `button` |
| Prozesswerte: Heißgas-, Verdampfer-, Verflüssigertemperatur, Heizstufe | `sensor` |
| Laufzeiten Verdichter / Notheizung | `sensor` (Statistik) |
| Aktion `isg.set_time_program` für Automationen | – |

Jeder Schreibvorgang wird **nachgelesen**: Übernimmt das ISG einen Wert nicht, gibt es eine Fehlermeldung
statt eines falschen Zustands. Ist das ISG nicht erreichbar, werden die Entitäten „nicht verfügbar“ und
unter *Reparaturen* erscheint ein Hinweis.

> ⚠️ **Haftungsausschluss** – die Integration ändert Einstellungen deiner Wärmepumpe. Nutzung auf eigene
> Gefahr. Nur Werte ändern, deren Wirkung du kennst.

## Getestet mit

- Tecalor THD 400 AL mit ISG web (Software v12.2.1)
- Home Assistant 2026.2 – 2026.12

Andere Stiebel-Eltron-/Tecalor-Anlagen nutzen dieselbe Weboberfläche, die **verfügbaren Seiten
unterscheiden sich aber je Modell**. Die Einstellungsseiten werden automatisch erkannt; wenn bei deinem
Modell etwas fehlt oder falsch ist, bitte ein Issue mit [Diagnose-Download](#diagnose) anlegen.

## Installation

### HACS / Marketplace (empfohlen)

1. HACS (Marketplace) → ⋮ → *Benutzerdefinierte Repositories* → URL `https://github.com/PaulKeule/ha-isg-web`,
   Typ *Integration*
2. **ISG Web – Stiebel Eltron & Tecalor** installieren, Home Assistant neu starten
3. *Einstellungen → Geräte & Dienste → Integration hinzufügen →* **ISG Web**, IP-Adresse des ISG eingeben

### Manuell

`custom_components/isg/` nach `/config/custom_components/isg/` kopieren und Home Assistant neu starten.

## Einrichtung

*Einstellungen → Geräte & Dienste → ISG Web → Konfigurieren*: die gewünschten ISG-Seiten anhaken
(z. B. *Heizen – Heizkurve HK1*). Jede Seite wird ein Gerät. Info-Werte und Zeitprogramme sind immer dabei.

Gespeicherte Seiten und optionale Einheiten-Korrekturen liegen in `/config/isg_local/`
(`pages/*.json`, `units.json` wie `{"val60": "K"}`) und bleiben bei Updates erhalten.

## Zeitprogramme

**Editor fürs Dashboard:** Gerät *ISG – Zeitprogramm-Editor* – Programm und Tag wählen, die Zeitfelder
füllen sich mit den Werten aus dem ISG; ändern und *Übernehmen* drücken. Weichen Tage einer Gruppe ab,
steht das im Attribut `abweichende_tage` der Tag-Auswahl.

**Automationen:**

```yaml
action: isg.set_time_program
data:
  program: warmwasser        # heizen_hk1 | heizen_hk2 | warmwasser | luefter
  days: [sa, so]             # mo di mi do fr sa so
  windows: "11:00-15:00"     # bis zu 3 Fenster in Viertelstunden oder "aus"
```

Zeitprogramme bitte nicht im Minutentakt umschreiben – das ISG speichert sie dauerhaft.

## Diagnose

*Einstellungen → Geräte & Dienste → ISG Web → ⋮ → Diagnose herunterladen* enthält die gelesenen Werte und
die Roh-Seiten des ISG. Bitte an Issues anhängen.

## Hinweise

- Abruf alle 2 Minuten, immer nur eine Anfrage gleichzeitig (das ISG ist ein kleines Gerät).
- Die ISG-Weboberfläche hat ab Werk kein Passwort – jeder im Netzwerk kann Einstellungen ändern. Schutz
  über das ISG-Menü *Sicherheit* ist möglich (Login wird von der Integration noch nicht unterstützt).
- Kein offizielles Produkt von Stiebel Eltron oder Tecalor. Markennamen gehören ihren Inhabern.

## Danksagung

Ursprünglich geschrieben von [Uhae](https://github.com/Uhae) als `ha_isg_local`; gepflegt von [PaulKeule](https://github.com/PaulKeule).

## Lizenz

[MIT](LICENSE)
