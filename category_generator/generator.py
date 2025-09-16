"""High level orchestration logic to generate category pages."""
from __future__ import annotations

from dataclasses import dataclass

from .html_transformer import RewriteSettings, rewrite_html
from .models import CategoryMetadata, GenerationResult, RewriteReport, TextContext
from .prompt_builder import PromptBuilder
from .llm import LanguageModel


@dataclass
class GenerationConfig:
    settings: RewriteSettings
    prompt_builder: PromptBuilder
    model: LanguageModel


class CategoryPageGenerator:
    """Rewrites existing HTML pages for new categories."""

    def __init__(self, config: GenerationConfig) -> None:
        self._settings = config.settings
        self._prompt_builder = config.prompt_builder
        self._model = config.model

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
        return GenerationResult(html=output_html, reports=parser_reports)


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
