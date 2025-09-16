from category_generator.html_transformer import RewriteSettings, rewrite_html
from category_generator.models import RewriteReport, TextContext


def test_rewrite_html_respects_skip_tags_and_rewrites_text():
    html = "<div><p>Alpha Beta</p><footer><p>Copyright 2025</p></footer></div>"
    settings = RewriteSettings(min_length=3, skip_tags={"footer"})

    def callback(text: str, context: TextContext) -> tuple[str, RewriteReport]:
        rewritten = text.upper()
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

    new_html, reports = rewrite_html(html, callback, settings)
    assert "ALPHA BETA" in new_html
    assert "Copyright 2025" in new_html
    statuses = {report.status for report in reports}
    assert "rewritten" in statuses
    assert any(report.reason == "tag-excluded" for report in reports if report.status == "skipped")
