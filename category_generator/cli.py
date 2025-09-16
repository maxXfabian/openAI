"""Command line entry point for the automated category generator."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List, Sequence

from .generator import CategoryPageGenerator, GenerationConfig
from .html_transformer import RewriteSettings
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
        required=True,
        help="Eine oder mehrere JSON-Dateien oder Verzeichnisse mit Kategoriemetadaten",
    )
    parser.add_argument("--output-dir", required=True, help="Zielverzeichnis für die neuen HTML-Dateien")
    parser.add_argument("--config", help="Optionale JSON-Datei mit Rewrite-Einstellungen")
    parser.add_argument(
        "--model",
        default="openai:gpt-4o-mini",
        help="Modellspezifikation, z.B. 'openai:gpt-4o-mini' oder 'mock'",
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
    generator = CategoryPageGenerator(GenerationConfig(settings=settings, prompt_builder=prompt_builder, model=model))

    metadata_paths = _resolve_metadata_paths(args.metadata)
    output_dir = Path(args.output_dir)

    results: List[tuple[CategoryMetadata, GenerationResult]] = []
    for metadata_path in metadata_paths:
        metadata = load_metadata(metadata_path)
        result = generator.generate(html, metadata, dry_run=args.dry_run)
        output_path = output_dir / f"{metadata.slug}.html"
        _write_output(output_path, result.html, dry_run=args.dry_run)
        results.append((metadata, result))
    if args.report:
        _write_report(Path(args.report), results)
    return results


def main(argv: Sequence[str] | None = None) -> None:
    parser = build_argument_parser()
    args = parser.parse_args(argv)
    run_from_args(args)


if __name__ == "__main__":  # pragma: no cover
    main()
