import io

import pytest

from scripts import download_docs


def test_reads_only_document_rows():
    markdown = """
See [terms](https://example.com/terms).
| File | URL |
|---|---|
| a.pdf | https://example.com/a.pdf |
| ../evil.pdf | https://example.com/b.pdf |
| c.pdf | http://example.com/not-https.pdf |
"""
    assert download_docs.parse_sources(markdown) == [("a.pdf", "https://example.com/a.pdf")]


def test_sources_file_has_unique_names():
    rows = download_docs.parse_sources(download_docs.SOURCES.read_text(encoding="utf-8"))
    names = [name for name, _ in rows]
    assert 15 <= len(names) <= 20
    assert len(names) == len(set(names))


def test_html_error_page_is_not_saved(monkeypatch, tmp_path):
    monkeypatch.setattr(
        download_docs.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"<html>Not found</html>")
    )
    target = tmp_path / "a.pdf"
    with pytest.raises(ValueError):
        download_docs.download("https://example.com/a.pdf", target)
    assert not target.exists()
