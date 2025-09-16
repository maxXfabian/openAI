"""Data models used throughout the category generator package."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple


@dataclass
class CategoryMetadata:
    """Describes the category that should be generated."""

    slug: str
    name: str
    description: str
    keywords: List[str] = field(default_factory=list)
    target_audience: Optional[str] = None
    tone_of_voice: Optional[str] = None
    unique_selling_points: List[str] = field(default_factory=list)
    language: str = "de"
    products: List[str] = field(default_factory=list)
    brand: Optional[str] = None
    color_palette: List[str] = field(default_factory=list)
    image_style: Optional[str] = None
    call_to_action_label: Optional[str] = None
    call_to_action_url: Optional[str] = None
    campaign_goal: Optional[str] = None

    @classmethod
    def from_dict(cls, data: dict) -> "CategoryMetadata":
        if "slug" not in data:
            raise ValueError("Category metadata requires a 'slug' field to generate file names.")
        if "name" not in data:
            raise ValueError("Category metadata requires a 'name' field describing the category title.")
        if "description" not in data:
            raise ValueError("Category metadata requires a 'description' field with a summary of the offer.")
        keywords = _normalize_list(data.get("keywords"))
        usp = _normalize_list(data.get("unique_selling_points") or data.get("usp"))
        products = _normalize_list(data.get("products"))
        color_palette = _normalize_list(data.get("color_palette") or data.get("brand_colors"))
        return cls(
            slug=str(data["slug"]).strip(),
            name=str(data["name"]).strip(),
            description=str(data["description"]).strip(),
            keywords=keywords,
            target_audience=_optional_string(data.get("target_audience")),
            tone_of_voice=_optional_string(data.get("tone_of_voice")),
            unique_selling_points=usp,
            language=(str(data.get("language", "de")).strip() or "de"),
            products=products,
            brand=_optional_string(data.get("brand")),
            color_palette=color_palette,
            image_style=_optional_string(data.get("image_style")),
            call_to_action_label=_optional_string(data.get("call_to_action_label")),
            call_to_action_url=_optional_string(data.get("call_to_action_url")),
            campaign_goal=_optional_string(data.get("campaign_goal")),
        )


def _optional_string(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    stripped = str(value).strip()
    return stripped or None


def _normalize_list(value: Optional[Iterable[str]]) -> List[str]:
    if value is None:
        return []
    result: List[str] = []
    for item in value:
        if item is None:
            continue
        text = str(item).strip()
        if text:
            result.append(text)
    return result


@dataclass(frozen=True)
class TextContext:
    """Describes the position of a text node within the HTML structure."""

    path: Tuple[str, ...]
    decorated_path: Tuple[str, ...]
    index: int

    @property
    def current_tag(self) -> Optional[str]:
        return self.path[-1] if self.path else None


@dataclass
class RewriteDecision:
    """Determines if a text node should be processed."""

    action: str
    reason: Optional[str] = None

    def __post_init__(self) -> None:
        if self.action not in {"rewrite", "skip"}:
            raise ValueError("RewriteDecision.action must be either 'rewrite' or 'skip'.")


@dataclass
class RewriteReport:
    """Detailed information about a rewritten (or skipped) text node."""

    index: int
    path: Tuple[str, ...]
    decorated_path: Tuple[str, ...]
    original_text: str
    rewritten_text: str
    status: str
    reason: Optional[str] = None

    def preview(self, limit: int = 120) -> dict:
        return {
            "index": self.index,
            "status": self.status,
            "reason": self.reason,
            "path": "/".join(self.decorated_path) or "<root>",
            "original": _truncate(self.original_text, limit),
            "rewritten": _truncate(self.rewritten_text, limit),
        }


@dataclass
class GenerationResult:
    """Represents the outcome of a generation run."""

    html: str
    reports: Sequence[RewriteReport]
    image_reports: Sequence["ImageGenerationReport"] = field(default_factory=tuple)

    def stats(self) -> dict:
        summary = {"rewritten": 0, "skipped": 0, "error": 0, "dry_run": 0}
        for report in self.reports:
            status = report.status
            if status not in summary:
                summary[status] = 0
            summary[status] += 1
        return summary

    def image_stats(self) -> dict:
        summary: dict[str, int] = {}
        for report in self.image_reports:
            summary.setdefault(report.status, 0)
            summary[report.status] += 1
        return summary


@dataclass
class ImageGenerationReport:
    """Report entry describing the outcome of image generation for a slot."""

    slot: str
    prompt: str
    alt_text: str
    status: str
    image_url: Optional[str] = None
    reason: Optional[str] = None

    def preview(self, limit: int = 160) -> dict:
        return {
            "slot": self.slot,
            "status": self.status,
            "reason": self.reason,
            "prompt": _truncate(self.prompt, limit),
            "alt_text": _truncate(self.alt_text, limit),
            "image_url": self.image_url,
        }


def _truncate(value: str, limit: int) -> str:
    if len(value) <= limit:
        return value
    return value[: limit - 1] + "…"


def slug_from_path(path: Path) -> str:
    """Derives a slug from a metadata file path."""

    name = path.stem.lower().replace(" ", "-")
    return "".join(ch for ch in name if ch.isalnum() or ch in {"-", "_"})
