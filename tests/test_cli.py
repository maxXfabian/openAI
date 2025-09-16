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
    assert results[0][0].slug == "gaming-laptops"
