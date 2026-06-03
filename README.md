# Lead-Qualitäts-Dashboard · Sonderimmobilien Reitanlagen

Ein eigenständiges, abhängigkeitsfreies Dashboard zur Bewertung der Lead-Qualität
aus dem Funnel „Sonderimmobilien / Reitanlagen".

## Öffnen

Einfach **`lead-qualitaets-dashboard.html`** im Browser öffnen – keine Installation,
kein Server, kein Internet nötig (Daten sind in die Datei eingebettet).

## Inhalt

- **KPIs:** echte Leads vs. Testdaten, Ø Quality-Score, A-Leads (Hot), explizite
  Kaufabsicht, per Recherche identifizierte Personen, Qualifiziert-Quote.
- **Lead-Aufkommen pro Monat** inkl. qualifizierter / in Beratung befindlicher Leads.
- **Verteilungen:** Qualitäts-Klassen (A/B/C), Status, Budget-Signal, Quelle/Kanal,
  Objekt-Interesse.
- **Lead-Liste:** durchsuchbar, filterbar (Status, Quelle, Klasse), sortierbar.
  Klick auf eine Zeile zeigt die **Score-Zusammensetzung** und die vollständige
  Anreicherungs-Recherche.

## Quality-Score (0–100, transparent)

Pro Lead aus nachvollziehbaren Signalen zusammengesetzt (Details siehe
`scripts/build_dashboard.py`):

| Signal | Punkte |
|---|---|
| Budget: „Ich möchte kaufen" | +35 |
| Budget: „grundsätzlich darstellbar" | +27 |
| Budget: „oberer Bereich" | +20 |
| Status Qualifiziert / In Beratung / Kontaktiert / Unbearbeitet | +25 / +18 / +8 / +5 |
| Status Absage | −12 |
| Person per Recherche identifiziert | +20 (bzw. nach Konfidenz skaliert) |
| Kontaktzeit angegeben | +5 |
| Telefon plausibel | +5 |
| E-Mail plausibel | +4 |
| Konkretes Objektinteresse | +4 |

**Klassen:** A · Hot (≥ 70) · B · Warm (45–69) · C · Cold (< 45).
Testdatensätze werden erkannt und aus allen Kennzahlen ausgeschlossen
(separate Klasse „Test").

## Neu generieren

```bash
python3 scripts/build_dashboard.py
```

Liest `data/leads.raw.json`, berechnet Scores + Aggregate und schreibt
`lead-qualitaets-dashboard.html` neu. Bei aktualisiertem CRM-Export einfach die
Roh-JSON ersetzen und das Skript erneut ausführen.

## Dateien

| Pfad | Zweck |
|---|---|
| `lead-qualitaets-dashboard.html` | Fertiges Dashboard (zum Öffnen) |
| `scripts/build_dashboard.py` | Build-Skript & Scoring-Modell |
| `scripts/template.html` | HTML/JS/CSS-Vorlage |
| `data/leads.raw.json` | Roh-Export der Leads |

> Hinweis: `data/leads.raw.json` und das generierte Dashboard enthalten
> personenbezogene Daten (Namen, Kontaktdaten, Recherche). Repository entsprechend
> vertraulich behandeln.
