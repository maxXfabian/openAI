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
        tone = metadata.tone_of_voice or "modern"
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
        color_line = (
            "Primäre Markenfarben: " + ", ".join(metadata.color_palette)
            if metadata.color_palette
            else "Nutze frische Farben, die zu maxxpromo.ch passen (z. B. dunkles Blau, lebendiges Orange, helle Grautöne)."
        )
        image_line = (
            f"Gewünschter Bildstil: {metadata.image_style}."
            if metadata.image_style
            else "Halte Bildideen in einem modernen, hochwertigen Mock-up-/Studio-Stil fest."
        )
        cta_line = (
            f"Bevorzugter Call-to-Action-Text: {metadata.call_to_action_label}."
            if metadata.call_to_action_label
            else "Formuliere einen klaren Call-to-Action, der Neugier und Handlung auslöst."
        )
        campaign_line = (
            f"Kampagnenziel: {metadata.campaign_goal}."
            if metadata.campaign_goal
            else "Fokussiere auf Beratungskompetenz und schnelle Umsetzung für Business-Kunden."
        )
        return (
            "Du bist Marken- und SEO-Texter:in für den B2B-Shop maxxpromo.ch. "
            f"Schreibe in {language} mit einem {tone}en Ton und liefere frische, klare Formulierungen. "
            f"{audience_line} {keywords_line} {color_line} {image_line} {cta_line} {campaign_line} "
            "Behalte strikt alle bestehenden HTML-Tags, Klassen und Datenattribute bei. "
            "Fülle jeden Textknoten präzise, vermeide Wiederholungen und nutze aktive Sprache. "
            "Sorge dafür, dass Listen, Karten und Highlight-Boxen prägnante Aussagen enthalten. "
            "Alle data-ai-slot-field-Elemente müssen konkrete Vorgaben für Bildmotiv, Stimmung, Perspektive, Licht und ggf. Personen liefern. "
            "Formuliere Alt-Texte barrierefrei und beschreibe den visuellen Fokus. "
            "Der Call-to-Action muss mit dem vorhandenen Button-HTML harmonieren (Link-Token __CATEGORY_CTA_URL__ nicht verändern)."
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
        brand_line = (
            f"Die Marke lautet {metadata.brand}."
            if metadata.brand
            else "Kommuniziere aus Sicht von maxxpromo.ch als verlässlicher Partner."
        )
        cta_label = metadata.call_to_action_label or "Jetzt entdecken"
        image_style = metadata.image_style or "Moderner Studio-Look"
        colors = ", ".join(metadata.color_palette) if metadata.color_palette else "Dunkelblau, Orange, Hellgrau"
        campaign_goal = metadata.campaign_goal or "Mehr qualifizierte Anfragen"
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
            f"Primäre Farben laut Briefing: {colors}.\n"
            f"Bevorzugter Bildstil laut Briefing: {image_style}.\n"
            f"Kampagnenziel: {campaign_goal}.\n"
            f"Call-to-Action-Text für Buttons: {cta_label}.\n"
            "Für data-ai-slot-field 'prompt' beschreibe das Bild in 2-3 Sätzen mit Motiv, Perspektive, Stimmung, Licht, Produktinszenierung und Zielgruppe. "
            "Für data-ai-slot-field 'style' ergänze ggf. Stil- oder Render-Hinweise (z. B. 3D-Mock-up, Studiofotografie, isometrisch). "
            "Für data-ai-slot-field 'alt' formuliere einen zugänglichen Alternativtext (max. 18 Wörter). "
            "Wichtig: behalte den Umfang ähnlich, lasse HTML-Entitäten unverändert und ersetze nur den reinen Textinhalt."
        )
