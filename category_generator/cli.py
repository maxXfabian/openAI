"""Command line entry point for the automated category generator."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Callable, List, Optional, Sequence

from .generator import CategoryPageGenerator, GenerationConfig
from .html_transformer import RewriteSettings
from .image_generation import ImageSettings, create_image_generator
from .llm import create_language_model
from .models import CategoryMetadata, GenerationResult, slug_from_path
from .prompt_builder import CategoryPromptBuilder


def load_metadata(path: Path) -> CategoryMetadata:
    data = _load_json(path)
    data.setdefault("slug", slug_from_path(path))
    return CategoryMetadata.from_dict(data)


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _resolve_metadata_paths(entries: Sequence[str]) -> List[Path]:
    paths: List[Path] = []
    for entry in entries:
        path = Path(entry)
        if path.is_dir():
            paths.extend(sorted(path.glob("*.json")))
        elif path.is_file():
            paths.append(path)
        else:
            raise FileNotFoundError(f"Metadata path {entry!r} does not exist")
    if not paths:
        raise ValueError("No metadata files found.")
    return paths


def _write_output(path: Path, content: str, *, dry_run: bool) -> None:
    if dry_run:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _write_report(path: Path, results: Sequence[tuple[CategoryMetadata, GenerationResult]]) -> None:
    report = []
    for metadata, result in results:
        report.append(
            {
                "slug": metadata.slug,
                "name": metadata.name,
                "stats": result.stats(),
                "items": [item.preview() for item in result.reports[:50]],
                "image_stats": result.image_stats(),
                "images": [entry.preview() for entry in result.image_reports],
            }
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generiert neue Kategorieseiten basierend auf einer Vorlage.")
    parser.add_argument("--base-html", required=True, help="Pfad zur bestehenden HTML-Vorlageseite")
    parser.add_argument(
        "--metadata",
        nargs="+",
        help="Eine oder mehrere JSON-Dateien oder Verzeichnisse mit Kategoriemetadaten",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Metadaten interaktiv abfragen (Kategorie, Keywords, CTA etc.)",
    )
    parser.add_argument("--output-dir", required=True, help="Zielverzeichnis für die neuen HTML-Dateien")
    parser.add_argument("--config", help="Optionale JSON-Datei mit Rewrite-Einstellungen")
    parser.add_argument(
        "--model",
        default="openai:gpt-4o-mini",
        help="Modellspezifikation, z.B. 'openai:gpt-4o-mini' oder 'mock'",
    )
    parser.add_argument("--image-model", help="Optionales Modell für die KI-Bildgenerierung, z.B. 'openai:gpt-image-1'")
    parser.add_argument("--image-size", default="1536x864", help="Ausgabegröße der erzeugten Bilder")
    parser.add_argument(
        "--image-placeholder",
        default=ImageSettings().placeholder_pattern,
        help="Platzhalter-URL falls keine Bilder generiert werden (nutzt {slot} als Platzhalter)",
    )
    parser.add_argument("--api-key", help="API-Schlüssel für den Modellanbieter (alternativ Umgebungsvariable nutzen)")
    parser.add_argument("--dry-run", action="store_true", help="Nur Analyse durchführen, keine Dateien schreiben und kein LLM aufrufen")
    parser.add_argument("--report", help="Pfad für eine JSON-Reportdatei mit allen Änderungen")
    return parser


def run_from_args(args: argparse.Namespace) -> Sequence[tuple[CategoryMetadata, GenerationResult]]:
    base_path = Path(args.base_html)
    if not base_path.is_file():
        raise FileNotFoundError(f"Base HTML file {base_path} konnte nicht gefunden werden.")
    html = base_path.read_text(encoding="utf-8")

    rewrite_config = _load_json(Path(args.config)) if args.config else None
    settings = RewriteSettings.from_dict(rewrite_config)

    model = create_language_model(args.model, api_key=args.api_key, dry_run=args.dry_run)
    prompt_builder = CategoryPromptBuilder()
    image_settings = ImageSettings(size=args.image_size, placeholder_pattern=args.image_placeholder)
    image_generator = None
    if args.image_model:
        image_generator = create_image_generator(args.image_model, api_key=args.api_key, dry_run=args.dry_run)
    generator = CategoryPageGenerator(
        GenerationConfig(
            settings=settings,
            prompt_builder=prompt_builder,
            model=model,
            image_generator=image_generator,
            image_settings=image_settings,
        )
    )

    metadata_items: List[tuple[CategoryMetadata, Optional[Path]]] = []
    if args.metadata:
        metadata_paths = _resolve_metadata_paths(args.metadata)
        for metadata_path in metadata_paths:
            metadata_items.append((load_metadata(metadata_path), metadata_path))
    if getattr(args, "interactive", False):
        metadata_items.append((prompt_for_metadata(), None))
    if not metadata_items:
        raise ValueError("Es wurden keine Metadaten angegeben. Verwenden Sie --metadata oder --interactive.")

    output_dir = Path(args.output_dir)

    results: List[tuple[CategoryMetadata, GenerationResult]] = []
    for metadata, _metadata_path in metadata_items:
        result = generator.generate(html, metadata, dry_run=args.dry_run)
        output_path = output_dir / f"{metadata.slug}.html"
        _write_output(output_path, result.html, dry_run=args.dry_run)
        results.append((metadata, result))
    if args.report:
        _write_report(Path(args.report), results)
    return results


def prompt_for_metadata(input_fn: Callable[[str], str] = input) -> CategoryMetadata:
    """Collects metadata interactively from the console."""

    print("Bitte gib die wichtigsten Eckpunkte für die neue Kategorie an. Leer lassen für Standardwerte.")

    name = _ask("Kategorie-Name", required=True, input_fn=input_fn)
    slug = _ask("Slug (leer = automatisch)", input_fn=input_fn)
    if not slug:
        slug = _slugify(name)
    description = _ask("Kurzbeschreibung (für Meta und Intro)", required=True, input_fn=input_fn)
    language = _ask("Sprache (z.B. de, en)", default="de", input_fn=input_fn)
    keywords = _ask_list("Keywords (Komma getrennt)", input_fn=input_fn)
    usp = _ask_list("Unique Selling Points (Komma oder Zeilen)", input_fn=input_fn)
    target = _ask("Zielgruppe", input_fn=input_fn)
    tone = _ask("Tonality (z.B. modern, professionell)", default="modern", input_fn=input_fn)
    products = _ask_list("Beispielprodukte (Komma oder Zeilen)", input_fn=input_fn)
    brand = _ask("Brand / Marke", default="maxxpromo", input_fn=input_fn)
    cta_label = _ask("Call-to-Action Label", default="Jetzt entdecken", input_fn=input_fn)
    cta_url = _ask("Call-to-Action Link (URL)", input_fn=input_fn)
    image_style = _ask("Visueller Bildstil (z.B. Studiofotografie, Mock-up)", input_fn=input_fn)
    colors = _ask_list("Farbpalette (Hex oder Begriffe, Komma getrennt)", input_fn=input_fn)
    campaign_goal = _ask("Kampagnenziel", input_fn=input_fn)

    payload = {
        "slug": slug,
        "name": name,
        "description": description,
        "language": language or "de",
        "keywords": keywords,
        "unique_selling_points": usp,
        "target_audience": target or None,
        "tone_of_voice": tone or None,
        "products": products,
        "brand": brand or None,
        "call_to_action_label": cta_label or None,
        "call_to_action_url": cta_url or None,
        "image_style": image_style or None,
        "color_palette": colors,
        "campaign_goal": campaign_goal or None,
    }
    return CategoryMetadata.from_dict(payload)


def _ask(question: str, *, required: bool = False, default: Optional[str] = None, input_fn: Callable[[str], str]) -> str:
    prompt = f"{question}"
    if default:
        prompt += f" [{default}]"
    prompt += ": "
    while True:
        value = input_fn(prompt).strip()
        if value:
            return value
        if default is not None:
            return default
        if not required:
            return ""
        print("Bitte einen Wert angeben.")


def _ask_list(question: str, *, input_fn: Callable[[str], str]) -> List[str]:
    raw = _ask(question, input_fn=input_fn)
    if not raw:
        return []
    parts = re.split(r"[;,\n]+", raw)
    return [part.strip() for part in parts if part.strip()]


def _slugify(value: str) -> str:
    cleaned = value.lower().replace(" ", "-")
    return "".join(ch for ch in cleaned if ch.isalnum() or ch in {"-", "_"})


def main(argv: Sequence[str] | None = None) -> None:
    parser = build_argument_parser()
    args = parser.parse_args(argv)
    run_from_args(args)


if __name__ == "__main__":  # pragma: no cover
    main()
