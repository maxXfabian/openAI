from category_generator.generator import CategoryPageGenerator, GenerationConfig
from category_generator.html_transformer import RewriteSettings
from category_generator.generator import CategoryPageGenerator, GenerationConfig
from category_generator.html_transformer import RewriteSettings
from category_generator.image_generation import ImageSettings, MockImageGenerator
from category_generator.llm import EchoLanguageModel
from category_generator.models import CategoryMetadata, TextContext
from category_generator.prompt_builder import ChatMessage, PromptBuilder


class SimplePromptBuilder(PromptBuilder):
    def build_messages(self, original_text: str, metadata: CategoryMetadata, context: TextContext):
        return [ChatMessage(role="user", content=f"{metadata.name}:{original_text}")]


def make_metadata() -> CategoryMetadata:
    return CategoryMetadata.from_dict(
        {
            "slug": "test",
            "name": "Test Kategorie",
            "description": "Beschreibung",
        }
    )


def test_generator_dry_run_keeps_original_html():
    html = "<div><p>Etwas Text</p></div>"
    metadata = make_metadata()
    config = GenerationConfig(
        settings=RewriteSettings(min_length=1),
        prompt_builder=SimplePromptBuilder(),
        model=EchoLanguageModel(),
    )
    generator = CategoryPageGenerator(config)
    result = generator.generate(html, metadata, dry_run=True)
    assert result.html == html
    assert any(report.status == "dry_run" for report in result.reports)
    assert result.image_reports == ()


def test_generator_rewrites_text_with_mock_model():
    html = "<div><p>Alt</p></div>"
    metadata = make_metadata()
    config = GenerationConfig(
        settings=RewriteSettings(min_length=1),
        prompt_builder=SimplePromptBuilder(),
        model=EchoLanguageModel(),
    )
    generator = CategoryPageGenerator(config)
    result = generator.generate(html, metadata)
    assert "Test Kategorie:Alt" in result.html
    assert any(report.status == "rewritten" for report in result.reports)


def test_generator_creates_placeholder_for_image_slots_without_generator():
    html = (
        '<figure data-ai-image-slot="hero" data-ai-final-prompt="__AI_SLOT_hero_PROMPT__">'
        '<img data-ai-slot="hero" src="__AI_SLOT_hero_IMAGE_URL__" alt="__AI_SLOT_hero_IMAGE_ALT__" />'
        '<p data-ai-slot="hero" data-ai-slot-field="prompt">Hero prompt text</p>'
        '<p data-ai-slot-field="style">Studio look</p>'
        '<p data-ai-slot-field="alt">Hero alt text</p>'
        "</figure>"
    )
    metadata = make_metadata()
    config = GenerationConfig(
        settings=RewriteSettings(min_length=1),
        prompt_builder=SimplePromptBuilder(),
        model=EchoLanguageModel(),
    )
    generator = CategoryPageGenerator(config)
    result = generator.generate(html, metadata)
    assert "__AI_SLOT" not in result.html
    assert "https://via.placeholder.com" in result.html
    assert any(report.status == "skipped" for report in result.image_reports)


def test_generator_uses_image_generator_when_available():
    html = (
        '<figure data-ai-image-slot="hero" data-ai-final-prompt="__AI_SLOT_hero_PROMPT__">'
        '<img data-ai-slot="hero" src="__AI_SLOT_hero_IMAGE_URL__" alt="__AI_SLOT_hero_IMAGE_ALT__" />'
        '<p data-ai-slot="hero" data-ai-slot-field="prompt">Hero prompt text</p>'
        '<p data-ai-slot-field="style">Studio look</p>'
        '<p data-ai-slot-field="alt">Hero alt text</p>'
        "</figure>"
    )
    metadata = make_metadata()
    config = GenerationConfig(
        settings=RewriteSettings(min_length=1),
        prompt_builder=SimplePromptBuilder(),
        model=EchoLanguageModel(),
        image_generator=MockImageGenerator(base_url="https://images.example"),
        image_settings=ImageSettings(size="1024x576", placeholder_pattern="placeholder-{slot}"),
    )
    generator = CategoryPageGenerator(config)
    result = generator.generate(html, metadata)
    assert "https://images.example" in result.html
    assert any(report.status == "generated" for report in result.image_reports)
    assert result.image_reports[0].prompt
