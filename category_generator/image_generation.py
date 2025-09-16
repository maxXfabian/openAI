"""Image generation helpers for the Magento-ready category pages."""
from __future__ import annotations

from dataclasses import dataclass
from html import escape as html_escape
from html.parser import HTMLParser
import os
from typing import Dict, List, Optional, Protocol, Sequence, Tuple

from .models import ImageGenerationReport


def _token(slot: str, field: str) -> str:
    return f"__AI_SLOT_{slot.upper()}_{field.upper()}__"


@dataclass(frozen=True)
class ImageSlot:
    """Describes an AI image slot inside the HTML template."""

    name: str
    prompt: str
    style: Optional[str]
    alt_text: str
    prompt_token: str
    src_token: str
    alt_token: str


@dataclass
class GeneratedImage:
    """Result returned by an :class:`ImageGenerator`."""

    url: Optional[str] = None
    b64_json: Optional[str] = None
    revised_prompt: Optional[str] = None


class ImageGenerator(Protocol):
    """Simple protocol used to abstract different image providers."""

    def generate(self, prompt: str, *, size: str) -> GeneratedImage:
        """Generates an image for the provided prompt."""


@dataclass
class ImageSettings:
    """Configuration for image generation."""

    size: str = "1536x864"
    placeholder_pattern: str = "https://via.placeholder.com/1536x864?text={slot}"

    def placeholder_for(self, slot: str) -> str:
        try:
            formatted = self.placeholder_pattern.format(slot=slot.replace("_", "+"))
        except KeyError:
            formatted = self.placeholder_pattern
        return formatted


def parse_image_slots(html: str) -> Sequence[ImageSlot]:
    """Extracts image slots defined via data attributes from the HTML."""

    parser = _ImageSlotParser()
    parser.feed(html)
    parser.close()
    slots: List[ImageSlot] = []
    for name, payload in parser.slots.items():
        tokens = parser.tokens.get(name, {})
        prompt_token = tokens.get("prompt") or _token(name, "prompt")
        src_token = tokens.get("src") or _token(name, "image_url")
        alt_token = tokens.get("alt") or _token(name, "image_alt")
        slots.append(
            ImageSlot(
                name=name,
                prompt=payload.get("prompt", "").strip(),
                style=(payload.get("style") or "").strip() or None,
                alt_text=(payload.get("alt") or "").strip(),
                prompt_token=prompt_token,
                src_token=src_token,
                alt_token=alt_token,
            )
        )
    return slots


def apply_image_generation(
    html: str,
    slots: Sequence[ImageSlot],
    generator: Optional[ImageGenerator],
    settings: ImageSettings,
    *,
    dry_run: bool = False,
) -> Tuple[str, Sequence[ImageGenerationReport]]:
    """Generates (or simulates) images for all detected slots."""

    reports: List[ImageGenerationReport] = []
    updated_html = html
    for slot in slots:
        base_prompt = slot.prompt.strip()
        if slot.style:
            final_prompt = f"{base_prompt} | Stil: {slot.style}"
        else:
            final_prompt = base_prompt
        alt_text = slot.alt_text.strip() or base_prompt or slot.name
        placeholder_src = settings.placeholder_for(slot.name)
        src_value = placeholder_src
        image_url: Optional[str] = None
        status = "skipped"
        reason: Optional[str] = None

        if not final_prompt:
            reason = "missing-prompt"
        elif dry_run:
            status = "dry_run"
            reason = "dry-run"
        elif generator is None:
            reason = "no-generator"
        else:
            try:
                generated = generator.generate(final_prompt, size=settings.size)
            except Exception as exc:  # pragma: no cover - depends on provider behaviour
                status = "error"
                reason = str(exc)
            else:
                if generated.b64_json:
                    src_value = f"data:image/png;base64,{generated.b64_json}"
                    status = "generated"
                elif generated.url:
                    src_value = generated.url
                    image_url = generated.url
                    status = "generated"
                else:
                    status = "error"
                    reason = "empty-response"

        if status == "skipped" and reason is None:
            reason = "no-prompt"

        updated_html = updated_html.replace(slot.src_token, src_value, 1)
        updated_html = updated_html.replace(slot.alt_token, html_escape(alt_text), 1)
        updated_html = updated_html.replace(slot.prompt_token, html_escape(final_prompt or alt_text), 1)

        reports.append(
            ImageGenerationReport(
                slot=slot.name,
                prompt=final_prompt or base_prompt,
                alt_text=alt_text,
                status=status,
                image_url=image_url,
                reason=reason,
            )
        )

    return updated_html, reports


class MockImageGenerator:
    """Simple generator that returns deterministic placeholder data."""

    def __init__(self, *, base_url: str = "https://via.placeholder.com/1536x864") -> None:
        self._base_url = base_url

    def generate(self, prompt: str, *, size: str) -> GeneratedImage:  # type: ignore[override]
        sanitized_prompt = "-".join(prompt.lower().split())[:50] or "image"
        return GeneratedImage(url=f"{self._base_url}?prompt={sanitized_prompt}&size={size}")


class OpenAIImageGenerator:
    """Image generator using the OpenAI Images API."""

    def __init__(self, model: str, api_key: Optional[str] = None) -> None:
        key = api_key or os.environ.get("OPENAI_API_KEY")
        if key is None:
            raise RuntimeError("OPENAI_API_KEY environment variable or api_key argument is required for image generation.")
        try:
            from openai import OpenAI  # type: ignore
        except ImportError as exc:  # pragma: no cover - import-time failure depends on environment
            raise RuntimeError("Das Paket 'openai' ist nicht installiert. Bitte 'pip install openai' ausführen.") from exc
        self._client = OpenAI(api_key=key)
        self._model = model

    def generate(self, prompt: str, *, size: str) -> GeneratedImage:  # type: ignore[override]
        response = self._client.images.generate(model=self._model, prompt=prompt, size=size)
        data = getattr(response, "data", None) or []
        if not data:
            return GeneratedImage()
        item = data[0]
        url = getattr(item, "url", None)
        b64_json = getattr(item, "b64_json", None)
        revised = getattr(item, "revised_prompt", None)
        return GeneratedImage(url=url, b64_json=b64_json, revised_prompt=revised)


def create_image_generator(spec: str, *, api_key: Optional[str] = None, dry_run: bool = False) -> ImageGenerator:
    """Factory that returns an :class:`ImageGenerator` for the given spec."""

    if dry_run:
        return MockImageGenerator()
    lowered = spec.lower()
    if lowered == "mock":
        return MockImageGenerator()
    if lowered.startswith("openai:"):
        _, model = spec.split(":", 1)
        return OpenAIImageGenerator(model=model, api_key=api_key)
    if lowered == "openai":
        return OpenAIImageGenerator(model="gpt-image-1", api_key=api_key)
    raise ValueError("Unsupported image model specification. Use 'openai:<model-name>' or 'mock'.")


class _ImageSlotParser(HTMLParser):
    """Internal HTML parser that extracts AI image slot definitions."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.slot_stack: List[Tuple[str, str]] = []
        self.field_stack: List[Tuple[Optional[str], str, str]] = []
        self.buffers: List[List[str]] = []
        self.slots: Dict[str, Dict[str, str]] = {}
        self.tokens: Dict[str, Dict[str, str]] = {}

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        self._handle_tag(tag, attrs)

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        self._handle_tag(tag, attrs, self_closing=True)

    def _handle_tag(
        self,
        tag: str,
        attrs: List[Tuple[str, Optional[str]]],
        self_closing: bool = False,
    ) -> None:
        attr_map = {name: value for name, value in attrs if value is not None}
        slot_attr = attr_map.get("data-ai-image-slot")
        if slot_attr:
            slot_name = slot_attr.strip()
            self.slot_stack.append((slot_name, tag))
            self.slots.setdefault(slot_name, {})
            tokens = self.tokens.setdefault(slot_name, {})
            if "data-ai-final-prompt" in attr_map:
                tokens.setdefault("prompt", attr_map["data-ai-final-prompt"])
            if "data-ai-src-token" in attr_map:
                tokens.setdefault("src", attr_map["data-ai-src-token"])
            if "data-ai-alt-token" in attr_map:
                tokens.setdefault("alt", attr_map["data-ai-alt-token"])

        slot_for_field: Optional[str] = None
        if attr_map.get("data-ai-slot"):
            slot_for_field = attr_map["data-ai-slot"]
        elif self.slot_stack:
            slot_for_field = self.slot_stack[-1][0]

        field = attr_map.get("data-ai-slot-field")
        if field:
            self.field_stack.append((slot_for_field, field, tag))
            self.buffers.append([])

        if tag == "img":
            slot = attr_map.get("data-ai-slot") or (self.slot_stack[-1][0] if self.slot_stack else None)
            if slot:
                tokens = self.tokens.setdefault(slot, {})
                if "src" not in tokens and "src" in attr_map:
                    tokens["src"] = attr_map["src"]
                if "alt" not in tokens and "alt" in attr_map:
                    tokens["alt"] = attr_map["alt"]
                if "data-ai-final-prompt" in attr_map:
                    tokens.setdefault("prompt", attr_map["data-ai-final-prompt"])

        if self_closing:
            self._handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if not self.buffers:
            return
        self.buffers[-1].append(data)

    def handle_endtag(self, tag: str) -> None:
        self._handle_endtag(tag)

    def _handle_endtag(self, tag: str) -> None:
        if self.field_stack and self.field_stack[-1][2] == tag:
            slot_name, field, _ = self.field_stack.pop()
            buffer = self.buffers.pop()
            text = "".join(buffer).strip()
            if slot_name and text:
                slot_payload = self.slots.setdefault(slot_name, {})
                slot_payload[field] = text
        if self.slot_stack and self.slot_stack[-1][1] == tag:
            self.slot_stack.pop()
