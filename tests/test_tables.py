from app import ingest
from app.tables import clean_cell, format_table


def test_rows_keep_their_column_names_and_subscripts():
    table = [["Symbol", "Min", "Max", "Unit"], ["V\nIN", "7", "12", "V"], ["T\nOP", "-40", "", "°C"]]
    assert format_table(table) == [
        "Symbol: VIN; Min: 7; Max: 12; Unit: V.",
        "Symbol: TOP; Min: -40; Unit: °C.",
    ]


def test_merged_first_column_is_repeated():
    table = [["Interval", "Action"], ["Weekly", "Check brushes"], [None, "Check oil"], [None, "Check rings"]]
    assert format_table(table)[2] == "Interval: Weekly; Action: Check rings."


def test_layout_boxes_are_not_tables():
    assert format_table([["Note"], ["Some text"]]) == []
    assert format_table([["", None, ""], ["", "", ""]]) == []
    assert format_table([["1", "2"], ["3", "4"]]) == []


def test_line_break_in_normal_text_becomes_a_space():
    assert clean_cell("evidence of\ncontamination") == "evidence of contamination"


class FakeReader:
    def __init__(self, path):
        page = type("Page", (), {"extract_text": lambda self: "plain text"})
        self.pages = [page(), page()]


def test_table_rows_are_added_to_the_right_page(monkeypatch, tmp_path):
    monkeypatch.setattr(ingest, "PdfReader", FakeReader)
    monkeypatch.setattr(ingest, "load_tables", lambda path: {2: "Min: 7."})
    assert ingest.load_pdf(tmp_path / "a.pdf") == [(1, "plain text"), (2, "plain text\nMin: 7.")]


def test_plain_text_is_used_when_pdfplumber_fails(monkeypatch, tmp_path):
    def broken(path):
        raise ValueError("not readable")

    monkeypatch.setattr(ingest, "PdfReader", FakeReader)
    monkeypatch.setattr(ingest, "load_tables", broken)
    assert ingest.load_pdf(tmp_path / "a.pdf") == [(1, "plain text"), (2, "plain text")]
