# Automatisches Kategorieseiten-Tool

Dieses Projekt stellt ein Kommandozeilenwerkzeug bereit, mit dem neue Kategorieseiten eines Webshops automatisiert aus dem HTML-Quellcode einer bestehenden Seite erzeugt werden. Ein Large Language Model (z. B. ChatGPT) passt dabei alle relevanten Texte an eine neue Produktkategorie an.

## Funktionsumfang

- **Magento-optimierte Vorlage:** Die enthaltene `base.html` orientiert sich am Look & Feel von maxxpromo.ch und liefert responsive, moderne Abschnitte für den Magento 2 Page Builder.
- **LLM-gestützte Texterstellung:** Texte werden mithilfe eines Chat-Modells für jede Zielkategorie neu geschrieben – inklusive SEO-Ausrichtung, CTA und Tonalität.
- **Interaktive Datenerfassung:** Auf Wunsch fragt das CLI die wichtigsten Eckpunkte (Kategorie, Keywords, CTA, Bildstil usw.) direkt im Terminal ab.
- **Automatische Bild-Prompts & KI-Grafiken:** Bildbereiche im Template enthalten `data-ai-slot-field`-Platzhalter. Das Tool erzeugt dafür detaillierte Prompts und kann optional sofort ein Bildmodell (z. B. OpenAI Images) ansprechen.
- **Feingranulare Steuerung:** Über eine Konfigurationsdatei lässt sich bestimmen, welche Textknoten ignoriert werden sollen (z. B. Footer, Skripte oder bestimmte Muster).
- **Batch-Verarbeitung & Reporting:** Mehrere Kategorien können in einem Durchlauf verarbeitet werden. Ein JSON-Report dokumentiert Text- und Bildänderungen.

## Projektstruktur

```
category_generator/
  cli.py                # Kommandozeilen-Interface
  generator.py          # Orchestrierung der LLM-Aufrufe
  html_transformer.py   # Parser und Textknoten-Handling
  image_generation.py   # Extrahiert Bild-Slots und spricht Bild-APIs an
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
  "call_to_action_label": "Jetzt Sortiment entdecken",
  "call_to_action_url": "https://www.maxxpromo.ch/gaming-laptops",
  "image_style": "Futuristischer Studio-Look mit Neonlicht",
  "color_palette": ["#182548", "#ff6a3d"],
  "language": "de"
}
```

Der `slug` bestimmt den Dateinamen der generierten HTML-Datei. Fehlt der Eintrag, wird er automatisch aus dem Dateinamen abgeleitet.

Alternativ kann das CLI die Angaben direkt im Terminal abfragen:

```bash
python -m category_generator.cli \
  --base-html examples/base.html \
  --interactive \
  --output-dir build/categories/interaktiv
```

Das Tool fragt nacheinander Kategorie, Beschreibung, Keywords, CTA-Text, Zielgruppe, Bildstil usw. ab und erzeugt daraus ein `CategoryMetadata`-Objekt.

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
  --image-model mock \
  --image-size 1536x864 \
  --report build/report.json
```

- `--metadata` akzeptiert mehrere Dateien oder Verzeichnisse.
- Mit `--dry-run` wird keine Ausgabe geschrieben und ein Mock-Modell genutzt.
- Mit `--model mock` lässt sich das eingebaute Echo-Modell verwenden, etwa für Tests ohne API-Zugriff.
- `--image-model` kann z. B. `openai:gpt-image-1` sein. Ohne Angabe werden Platzhalterbilder verlinkt.

### KI-Bilder

- Das Template enthält Abschnitte mit `data-ai-image-slot`. Für jeden Slot schreibt das LLM drei Texte: Prompt, Stilhinweis und Alt-Text.
- Falls `--image-model` gesetzt ist, werden die Prompts an den angegebenen Bildanbieter gesendet. Unterstützt werden OpenAI (`openai:<modell>`) und der Mock-Generator.
- Bilddaten werden direkt in das HTML injiziert (`data:image/png;base64,...`) oder als URL verlinkt. Ohne Modell bleibt ein Platzhalter (`https://via.placeholder.com/...`).
- Die finalen Prompts sind zusätzlich als `data-ai-final-prompt` im HTML hinterlegt – hilfreich, falls Bilder später neu erzeugt werden sollen.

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

### Magento 2 Integration

1. Im Magento Page Builder ein neues **HTML**-Element platzieren.
2. Den generierten HTML-Quelltext unverändert einfügen. Die eingebetteten Styles, Klassen (`mp-*`) und Datenattribute (`data-ai-*`) sind bereits für das maxxpromo-Design optimiert.
3. Falls eigene Links benötigt werden, lediglich die Tokens `__CATEGORY_CTA_URL__` ersetzen – der Generator übernimmt dies automatisch aus den Metadaten.
4. Optional können die hinterlegten KI-Bildprompts (`data-ai-final-prompt`) für spätere Re-Generierungen genutzt werden.

## Tests

Pytest-Testlauf:

```bash
pytest
```

## Lizenz

Dieses Projekt ist als Beispiel gedacht und kann beliebig erweitert werden.
