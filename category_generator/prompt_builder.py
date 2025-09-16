"""Prompt building utilities for the category generator."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, Sequence

from .models import CategoryMetadata, TextContext


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str


class PromptBuilder(Protocol):
    def build_messages(
        self,
        original_text: str,
        metadata: CategoryMetadata,
        context: TextContext,
    ) -> Sequence[ChatMessage]:
        """Constructs a list of chat messages for the language model."""


class CategoryPromptBuilder:
    """Default prompt builder used for rewriting category content."""

    def build_messages(
        self,
        original_text: str,
        metadata: CategoryMetadata,
        context: TextContext,
    ) -> Sequence[ChatMessage]:
        system_prompt = self._build_system_prompt(metadata)
        user_prompt = self._build_user_prompt(original_text, metadata, context)
        return [
            ChatMessage(role="system", content=system_prompt),
            ChatMessage(role="user", content=user_prompt),
        ]

    def _build_system_prompt(self, metadata: CategoryMetadata) -> str:
        tone = metadata.tone_of_voice or "professionell"
        language = metadata.language or "de"
        usp = "\n".join(f"- {item}" for item in metadata.unique_selling_points) or "- Betone die wichtigsten Vorteile."
        audience_line = (
            f"Die Zielgruppe sind: {metadata.target_audience}."
            if metadata.target_audience
            else "Schreibe für eine breit gefächerte Zielgruppe."
        )
        keywords_line = (
            "Relevante Suchbegriffe: " + ", ".join(metadata.keywords)
            if metadata.keywords
            else "Nutze sinnvolle Suchbegriffe, ohne Keyword-Stuffing."
        )
        return (
            "Du bist ein professioneller SEO-Texter für einen Onlineshop. "
            f"Schreibe in {language} mit einem {tone}en Ton. "
            f"{audience_line} {keywords_line} "
            "Nutze natürliche Sprache, vermeide Wiederholungen und halte dich eng an die vorgegebene Struktur. "
            "Wenn Produktlisten vorhanden sind, verwende sie als Inspiration für Features. "
            "Alle Ausgaben müssen HTML-kompatibel sein ohne zusätzliche Tags hinzuzufügen oder zu entfernen."
            "\n\nEinzigartige Verkaufsargumente:\n"
            f"{usp}"
        )

    def _build_user_prompt(
        self,
        original_text: str,
        metadata: CategoryMetadata,
        context: TextContext,
    ) -> str:
        product_lines = "\n".join(f"- {name}" for name in metadata.products)
        if not product_lines:
            product_lines = "- Nutze allgemeine, aber spezifische Beispielprodukte."
        brand_line = f"Die Marke lautet {metadata.brand}." if metadata.brand else "Beziehe dich neutral auf Marken."
        path = "/".join(context.decorated_path) or "root"
        original_snippet = original_text.strip()
        return (
            f"Aktueller HTML-Kontext: {path}\n"
            "Ursprünglicher Text:\n"
            f"\"\"\"{original_snippet}\"\"\"\n\n"
            f"Passe den Text exakt für die Kategorie '{metadata.name}' an. "
            f"Kurze Übersicht zur neuen Kategorie: {metadata.description}\n"
            f"Produkte / Inspiration:\n{product_lines}\n"
            f"{brand_line}\n"
            "Wichtig: behalte den Umfang ähnlich, lasse HTML-Entitäten unverändert und ersetze nur den reinen Textinhalt."
        )
