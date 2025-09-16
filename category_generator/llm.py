"""Language model abstractions used by the generator."""
from __future__ import annotations

import os
from typing import Optional, Protocol, Sequence

from .prompt_builder import ChatMessage


class LanguageModel(Protocol):
    """Abstracts the interaction with a language model provider."""

    def generate(self, messages: Sequence[ChatMessage]) -> str:
        """Generates a response for the provided messages."""


class EchoLanguageModel:
    """Simple language model used for testing and dry-run scenarios."""

    def generate(self, messages: Sequence[ChatMessage]) -> str:  # type: ignore[override]
        if not messages:
            return ""
        return messages[-1].content


class OpenAIChatLanguageModel:
    """Language model implementation using the OpenAI Responses API."""

    def __init__(self, model: str, api_key: Optional[str] = None) -> None:
        self.model = model
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        if self.api_key is None:
            raise RuntimeError("OPENAI_API_KEY environment variable or api_key argument is required.")
        try:
            from openai import OpenAI  # type: ignore
        except ImportError as exc:  # pragma: no cover - ImportError path
            raise RuntimeError(
                "Das Paket 'openai' ist nicht installiert. Bitte installieren Sie es mit 'pip install openai'."
            ) from exc
        self._client = OpenAI(api_key=self.api_key)

    def generate(self, messages: Sequence[ChatMessage]) -> str:  # type: ignore[override]
        payload = [
            {"role": message.role, "content": message.content}
            for message in messages
        ]
        try:
            response = self._client.chat.completions.create(model=self.model, messages=payload)
        except AttributeError:
            response = self._client.responses.create(model=self.model, input=payload)
            chunks = response.output or []
            for chunk in chunks:
                if chunk.type == "output_text":
                    return chunk.text
            return ""
        choices = getattr(response, "choices", [])
        if not choices:
            return ""
        message = choices[0].get("message") if isinstance(choices[0], dict) else choices[0].message
        if not message:
            return ""
        content = message.get("content") if isinstance(message, dict) else message.content
        if isinstance(content, list):
            texts = [item.get("text", "") for item in content if isinstance(item, dict)]
            return "".join(texts)
        return content or ""


def create_language_model(spec: str, *, api_key: Optional[str] = None, dry_run: bool = False) -> LanguageModel:
    """Factory creating a language model implementation based on a spec string."""

    if dry_run:
        return EchoLanguageModel()
    if spec.lower() == "mock":
        return EchoLanguageModel()
    if spec.startswith("openai:"):
        _, model_name = spec.split(":", 1)
        return OpenAIChatLanguageModel(model=model_name, api_key=api_key)
    if spec == "openai":
        return OpenAIChatLanguageModel(model="gpt-4o-mini", api_key=api_key)
    raise ValueError(
        "Unsupported model specification. Use 'openai:<model-name>' or 'mock'."
    )
