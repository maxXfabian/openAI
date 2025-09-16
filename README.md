# Automatisches Kategorieseiten-Tool

Dieses Projekt stellt ein Kommandozeilenwerkzeug bereit, mit dem neue Kategorieseiten eines Webshops automatisiert aus dem HTML-Quellcode einer bestehenden Seite erzeugt werden. Ein Large Language Model (z. B. ChatGPT) passt dabei alle relevanten Texte an eine neue Produktkategorie an.

## Funktionsumfang

- **Vorlagenbasierte Generierung:** Eine vorhandene HTML-Kategorieseite dient als Strukturvorlage.
- **LLM-gestützte Texterstellung:** Texte werden mithilfe eines Chat-Modells für jede Zielkategorie neu geschrieben.
- **Feingranulare Steuerung:** Über eine Konfigurationsdatei lässt sich bestimmen, welche Textknoten ignoriert werden sollen (z. B. Footer, Skripte oder bestimmte Muster).
- **Batch-Verarbeitung:** Mehrere Kategorien können in einem Durchlauf verarbeitet werden.
- **Reports:** Optional wird ein JSON-Report mit allen vorgenommenen Anpassungen erstellt.

## Projektstruktur

```
category_generator/
  cli.py                # Kommandozeilen-Interface
  generator.py          # Orchestrierung der LLM-Aufrufe
  html_transformer.py   # Parser und Textknoten-Handling
  llm.py                # Abstraktion der Sprachmodelle
  models.py             # Datamodelle und Hilfsfunktionen
  prompt_builder.py     # Erstellung der ChatGPT-Prompts
examples/
  base.html             # Beispielhafte Ausgangs-Kategorieseite
  metadata/             # Muster-Metadaten für neue Kategorien
  rewrite-config.json   # Beispielhafte Rewrite-Einstellungen
```

## Installation

1. Python 3.11 oder neuer installieren.
2. Repository klonen bzw. bereitstellen.
3. Abhängigkeiten installieren (für OpenAI-Anbindung):
   ```bash
   pip install openai
   ```

Optional können für statische Analysen `ruff`, `black`, `pytest` etc. genutzt werden (im Container bereits vorinstalliert).

## Nutzung

### Metadaten vorbereiten

Für jede gewünschte Kategorie wird eine JSON-Datei mit Metadaten benötigt. Ein Minimalbeispiel:

```json
{
  "slug": "gaming-laptops",
  "name": "Gaming Laptops",
  "description": "Leistungsstarke Notebooks für anspruchsvolle Gamerinnen und Gamer.",
  "keywords": ["gaming laptop", "RTX"],
  "unique_selling_points": [
    "Aktuelle Grafikchips",
    "Schnelle Displays"
  ],
  "products": ["Modell A", "Modell B"],
  "language": "de"
}
```

Der `slug` bestimmt den Dateinamen der generierten HTML-Datei. Fehlt der Eintrag, wird er automatisch aus dem Dateinamen abgeleitet.

### Konfiguration

Die optionale Konfigurationsdatei `rewrite-config.json` steuert das Verhalten des HTML-Parsers:

- `min_length`: Mindestanzahl von Zeichen, bevor ein Text überarbeitet wird.
- `skip_tags`: Tags, deren Inhalte komplett ignoriert werden.
- `skip_paths`: Pfade innerhalb der DOM-Hierarchie, die ausgelassen werden (z. B. `html/body/footer`).
- `skip_if_contains`: Texte mit bestimmten Teilstrings werden nicht geändert.
- `skip_if_matches`: Reguläre Ausdrücke, die zum Überspringen führen.

### Beispielaufruf

```bash
python -m category_generator.cli \
  --base-html examples/base.html \
  --metadata examples/metadata \
  --output-dir build/categories \
  --config examples/rewrite-config.json \
  --model openai:gpt-4o-mini \
  --report build/report.json
```

- `--metadata` akzeptiert mehrere Dateien oder Verzeichnisse.
- Mit `--dry-run` wird keine Ausgabe geschrieben und ein Mock-Modell genutzt.
- Mit `--model mock` lässt sich das eingebaute Echo-Modell verwenden, etwa für Tests ohne API-Zugriff.

### Dry-Run

```bash
python -m category_generator.cli \
  --base-html examples/base.html \
  --metadata examples/metadata/gaming-laptops.json \
  --output-dir build/categories \
  --model mock \
  --dry-run \
  --report build/preview.json
```

## Tests

Pytest-Testlauf:

```bash
pytest
```

## Lizenz

Dieses Projekt ist als Beispiel gedacht und kann beliebig erweitert werden.
