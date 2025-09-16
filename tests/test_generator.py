from category_generator.generator import CategoryPageGenerator, GenerationConfig
from category_generator.html_transformer import RewriteSettings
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
