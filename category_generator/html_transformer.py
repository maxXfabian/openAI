"""Utilities for processing and rewriting HTML documents."""
from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
import re
from typing import Callable, Iterable, List, Optional, Sequence

from .models import RewriteDecision, RewriteReport, TextContext


@dataclass
class TagNode:
    name: str
    descriptor: str


class _RewritingHTMLParser(HTMLParser):
    def __init__(
        self,
        callback: Callable[[str, TextContext], tuple[str, Optional[RewriteReport]]],
        settings: "RewriteSettings",
    ) -> None:
        super().__init__(convert_charrefs=False)
        self._callback = callback
        self._settings = settings
        self._tag_stack: List[TagNode] = []
        self._output: List[str] = []
        self._text_index = 0
        self._reports: List[RewriteReport] = []

    def handle_starttag(self, tag: str, attrs: Sequence[tuple[str, Optional[str]]]) -> None:
        descriptor = _compose_descriptor(tag, attrs)
        self._tag_stack.append(TagNode(tag, descriptor))
        text = self.get_starttag_text()
        self._output.append(text if text is not None else _serialize_start_tag(tag, attrs))

    def handle_startendtag(self, tag: str, attrs: Sequence[tuple[str, Optional[str]]]) -> None:
        descriptor = _compose_descriptor(tag, attrs)
        self._output.append(self.get_starttag_text() or _serialize_self_closing(tag, attrs))
        self._tag_stack.append(TagNode(tag, descriptor))
        self._tag_stack.pop()

    def handle_endtag(self, tag: str) -> None:
        self._pop_tag(tag)
        self._output.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if not data:
            return
        if not self._tag_stack:
            self._output.append(data)
            return
        if self._settings.skip_due_to_tag(self._tag_stack):
            self._output.append(data)
            self._reports.append(
                RewriteReport(
                    index=self._text_index,
                    path=tuple(node.name for node in self._tag_stack),
                    decorated_path=tuple(node.descriptor for node in self._tag_stack),
                    original_text=data,
                    rewritten_text=data,
                    status="skipped",
                    reason="tag-excluded",
                )
            )
            self._text_index += 1
            return
        context = TextContext(
            path=tuple(node.name for node in self._tag_stack),
            decorated_path=tuple(node.descriptor for node in self._tag_stack),
            index=self._text_index,
        )
        decision = self._settings.decide(data, context)
        if decision.action == "skip":
            self._output.append(data)
            self._reports.append(
                RewriteReport(
                    index=self._text_index,
                    path=context.path,
                    decorated_path=context.decorated_path,
                    original_text=data,
                    rewritten_text=data,
                    status="skipped",
                    reason=decision.reason,
                )
            )
            self._text_index += 1
            return
        replaced, report = self._callback(data, context)
        self._output.append(replaced)
        if report is None:
            report = RewriteReport(
                index=self._text_index,
                path=context.path,
                decorated_path=context.decorated_path,
                original_text=data,
                rewritten_text=replaced,
                status="rewritten" if replaced != data else "skipped",
                reason=None if replaced != data else "unchanged",
            )
        self._reports.append(report)
        self._text_index += 1

    def handle_comment(self, data: str) -> None:
        self._output.append(f"<!--{data}-->")

    def handle_decl(self, decl: str) -> None:
        self._output.append(f"<!{decl}>")

    def handle_pi(self, data: str) -> None:
        self._output.append(f"<?{data}>")

    def handle_entityref(self, name: str) -> None:
        self._output.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self._output.append(f"&#{name};")

    def get_html(self) -> str:
        return "".join(self._output)

    def reports(self) -> Sequence[RewriteReport]:
        return self._reports

    def _pop_tag(self, tag: str) -> None:
        for idx in range(len(self._tag_stack) - 1, -1, -1):
            if self._tag_stack[idx].name == tag:
                del self._tag_stack[idx:]
                return
        if self._tag_stack:
            self._tag_stack.pop()


class RewriteSettings:
    """Configuration describing which nodes should be rewritten."""

    def __init__(
        self,
        *,
        min_length: int = 12,
        skip_tags: Optional[Iterable[str]] = None,
        skip_paths: Optional[Iterable[Iterable[str]]] = None,
        skip_if_contains: Optional[Iterable[str]] = None,
        skip_if_matches: Optional[Iterable[str]] = None,
        skip_if_all_caps: bool = True,
    ) -> None:
        self.min_length = min_length
        default_skip_tags = {"script", "style"}
        provided_tags = {tag.lower() for tag in (skip_tags or [])}
        self.skip_tags = default_skip_tags | provided_tags
        self.skip_paths = [tuple(path) for path in (skip_paths or [])]
        self.skip_if_contains = [needle for needle in (skip_if_contains or [])]
        self.skip_if_matches = [re.compile(pattern) for pattern in (skip_if_matches or [])]
        self.skip_if_all_caps = skip_if_all_caps

    @classmethod
    def from_dict(cls, data: Optional[dict]) -> "RewriteSettings":
        if not data:
            return cls()
        skip_paths = [tuple(entry.split("/")) for entry in data.get("skip_paths", [])]
        return cls(
            min_length=int(data.get("min_length", 12)),
            skip_tags=data.get("skip_tags"),
            skip_paths=skip_paths,
            skip_if_contains=data.get("skip_if_contains"),
            skip_if_matches=data.get("skip_if_matches"),
            skip_if_all_caps=bool(data.get("skip_if_all_caps", True)),
        )

    def skip_due_to_tag(self, stack: Sequence[TagNode]) -> bool:
        return any(node.name.lower() in self.skip_tags for node in stack)

    def decide(self, text: str, context: TextContext) -> RewriteDecision:
        stripped = text.strip()
        if not stripped:
            return RewriteDecision("skip", "whitespace")
        if self.skip_if_all_caps and stripped.isupper() and any(ch.isalpha() for ch in stripped):
            return RewriteDecision("skip", "all-caps")
        for skip_tag in self.skip_tags:
            if context.current_tag and context.current_tag.lower() == skip_tag:
                return RewriteDecision("skip", f"tag-{skip_tag}")
        for path in self.skip_paths:
            if len(context.decorated_path) >= len(path) and context.decorated_path[: len(path)] == path:
                return RewriteDecision("skip", "path-excluded")
        if len(stripped) < self.min_length and not _contains_sentence_like_content(stripped):
            return RewriteDecision("skip", "too-short")
        lowered = stripped.lower()
        for needle in self.skip_if_contains:
            if needle.lower() in lowered:
                return RewriteDecision("skip", f"contains:{needle}")
        for pattern in self.skip_if_matches:
            if pattern.search(stripped):
                return RewriteDecision("skip", "pattern-match")
        return RewriteDecision("rewrite")


def rewrite_html(
    html: str,
    callback: Callable[[str, TextContext], tuple[str, Optional[RewriteReport]]],
    settings: RewriteSettings,
) -> tuple[str, Sequence[RewriteReport]]:
    parser = _RewritingHTMLParser(callback, settings)
    parser.feed(html)
    parser.close()
    return parser.get_html(), parser.reports()


def _compose_descriptor(tag: str, attrs: Sequence[tuple[str, Optional[str]]]) -> str:
    attr_map = {key: value for key, value in attrs if value is not None}
    descriptor = tag
    element_id = attr_map.get("id")
    if element_id:
        descriptor += f"#{element_id}"
    classes = attr_map.get("class")
    if classes:
        descriptor += "." + ".".join(classes.split())
    return descriptor


def _serialize_start_tag(tag: str, attrs: Sequence[tuple[str, Optional[str]]]) -> str:
    rendered_attrs = "".join(
        f" {name}={_quote(value)}" if value is not None else f" {name}"
        for name, value in attrs
    )
    return f"<{tag}{rendered_attrs}>"


def _serialize_self_closing(tag: str, attrs: Sequence[tuple[str, Optional[str]]]) -> str:
    rendered_attrs = "".join(
        f" {name}={_quote(value)}" if value is not None else f" {name}"
        for name, value in attrs
    )
    return f"<{tag}{rendered_attrs} />"


def _quote(value: str) -> str:
    quote_char = '"' if '"' not in value else "'"
    return f"{quote_char}{value}{quote_char}"


def _contains_sentence_like_content(text: str) -> bool:
    if any(ch.isalpha() for ch in text) and " " in text:
        return True
    if any(ch in ".!?" for ch in text):
        return True
    return False
