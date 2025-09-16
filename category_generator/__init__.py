"""Automatisches Tool zur Generierung von Webshop-Kategorieseiten."""
from .cli import main
from .generator import CategoryPageGenerator, GenerationConfig
from .html_transformer import RewriteSettings
from .models import CategoryMetadata
from .prompt_builder import CategoryPromptBuilder
from .llm import create_language_model

__all__ = [
    "main",
    "CategoryPageGenerator",
    "GenerationConfig",
    "RewriteSettings",
    "CategoryMetadata",
    "CategoryPromptBuilder",
    "create_language_model",
]
