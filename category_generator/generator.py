"""High level orchestration logic to generate category pages."""
from __future__ import annotations

from dataclasses import dataclass, field

from .html_transformer import RewriteSettings, rewrite_html
from .image_generation import (
    ImageGenerator,
    ImageGenerationReport,
    ImageSettings,
    apply_image_generation,
    parse_image_slots,
)
from .models import CategoryMetadata, GenerationResult, RewriteReport, TextContext
from .prompt_builder import PromptBuilder
from .llm import LanguageModel


@dataclass
class GenerationConfig:
    settings: RewriteSettings
    prompt_builder: PromptBuilder
    model: LanguageModel
    image_generator: ImageGenerator | None = None
    image_settings: ImageSettings = field(default_factory=ImageSettings)


class CategoryPageGenerator:
    """Rewrites existing HTML pages for new categories."""

    def __init__(self, config: GenerationConfig) -> None:
        self._settings = config.settings
        self._prompt_builder = config.prompt_builder
        self._model = config.model
        self._image_generator = config.image_generator
        self._image_settings = config.image_settings

    def generate(
        self,
        html: str,
        metadata: CategoryMetadata,
        *,
        dry_run: bool = False,
    ) -> GenerationResult:
        def _callback(text: str, context: TextContext) -> tuple[str, RewriteReport]:
            prefix, core, suffix = _split_whitespace(text)
            if not core:
                report = RewriteReport(
                    index=context.index,
                    path=context.path,
                    decorated_path=context.decorated_path,
                    original_text=text,
                    rewritten_text=text,
                    status="skipped",
                    reason="whitespace",
                )
                return text, report
            if dry_run:
                report = RewriteReport(
                    index=context.index,
                    path=context.path,
                    decorated_path=context.decorated_path,
                    original_text=text,
                    rewritten_text=text,
                    status="dry_run",
                    reason="dry-run",
                )
                return text, report
            messages = self._prompt_builder.build_messages(core, metadata, context)
            replacement = self._model.generate(messages).strip()
            if not replacement:
                report = RewriteReport(
                    index=context.index,
                    path=context.path,
                    decorated_path=context.decorated_path,
                    original_text=text,
                    rewritten_text=text,
                    status="error",
                    reason="empty-response",
                )
                return text, report
            rewritten = prefix + replacement + suffix
            report = RewriteReport(
                index=context.index,
                path=context.path,
                decorated_path=context.decorated_path,
                original_text=text,
                rewritten_text=rewritten,
                status="rewritten",
                reason=None,
            )
            return rewritten, report

        output_html, parser_reports = rewrite_html(html, _callback, self._settings)
        output_html = _apply_metadata_tokens(output_html, metadata)
        image_slots = parse_image_slots(output_html)
        image_reports: tuple[ImageGenerationReport, ...] | tuple[()] = ()
        if image_slots:
            output_html, image_report_seq = apply_image_generation(
                output_html,
                image_slots,
                self._image_generator,
                self._image_settings,
                dry_run=dry_run,
            )
            image_reports = tuple(image_report_seq)
        return GenerationResult(html=output_html, reports=parser_reports, image_reports=image_reports)


def _split_whitespace(value: str) -> tuple[str, str, str]:
    if not value:
        return "", "", ""
    start = 0
    while start < len(value) and value[start].isspace():
        start += 1
    end = len(value)
    while end > start and value[end - 1].isspace():
        end -= 1
    return value[:start], value[start:end], value[end:]


def _apply_metadata_tokens(html: str, metadata: CategoryMetadata) -> str:
    replacements = {
        "__CATEGORY_CTA_URL__": metadata.call_to_action_url or "#",
        "__CATEGORY_BRAND__": metadata.brand or metadata.name,
        "__CATEGORY_SLUG__": metadata.slug,
    }
    for token, value in replacements.items():
        html = html.replace(token, value)
    return html
