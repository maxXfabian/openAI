import json
from pathlib import Path

from category_generator import cli


def test_cli_dry_run_generates_report(tmp_path: Path):
    base_html = Path("examples/base.html")
    metadata = Path("examples/metadata/gaming-laptops.json")
    output_dir = tmp_path / "out"
    report_path = tmp_path / "report.json"

    args = cli.build_argument_parser().parse_args(
        [
            "--base-html",
            str(base_html),
            "--metadata",
            str(metadata),
            "--output-dir",
            str(output_dir),
            "--model",
            "mock",
            "--dry-run",
            "--report",
            str(report_path),
        ]
    )

    results = cli.run_from_args(args)

    assert not output_dir.exists()
    assert report_path.is_file()
    report_content = json.loads(report_path.read_text(encoding="utf-8"))
    assert report_content
    stats = report_content[0]["stats"]
    assert stats["dry_run"] > 0
    image_stats = report_content[0]["image_stats"]
    assert image_stats.get("dry_run") >= 1
    assert results[0][0].slug == "gaming-laptops"


def test_prompt_for_metadata_slug_generation(monkeypatch):
    responses = iter(
        [
            "Premium Outdoor Gadgets",
            "",  # slug -> auto
            "Robuste Gadgets für das Abenteuer",
            "de",
            "Outdoor,Gadget",
            "Wetterfest,leicht",
            "Marketing Teams",
            "energetisch",
            "Taschenlampe,Powerbank",
            "maxxpromo",
            "Jetzt Sortiment entdecken",
            "https://example.com",
            "Studio",  # image style
            "#112233,#ffaa00",
            "Leads",
        ]
    )

    monkeypatch.setattr("builtins.input", lambda prompt="": next(responses))
    metadata = cli.prompt_for_metadata(lambda prompt="": next(responses))
    assert metadata.slug == "premium-outdoor-gadgets"
    assert metadata.call_to_action_url == "https://example.com"
    assert metadata.image_style == "Studio"
