"""Read tables from a PDF with pdfplumber and write every row as a sentence with its column names.

Plain text extraction gives "VIN 7 7.0 12 V", where the meaning of each number is lost. Here the row
becomes "Symbol: VIN; Min: 7; Typ: 7.0; Max: 12; Unit: V", which still makes sense inside a chunk.
"""
import logging
import re
from pathlib import Path

import pdfplumber

logger = logging.getLogger(__name__)
MAX_CELL = 200  # longer "cells" are usually page layout, not a real table


def clean_cell(cell: str | None) -> str:
    # A subscript is extracted as a second line: "V\nIN" is VIN.
    text = re.sub(r"^(\w)\n(?=\S)", r"\1", cell or "")
    return " ".join(text.split())


def format_table(rows: list[list[str | None]]) -> list[str]:
    """Return one sentence per data row, or nothing if this does not look like a table with a header."""
    if len(rows) < 2:
        return []
    header = [clean_cell(cell) for cell in rows[0]]
    named = [name for name in header if re.search(r"[^\W\d_]", name)]
    if len(named) < 2 or len(named) < len(header) / 2 or max(map(len, header)) > MAX_CELL:
        return []
    result = []
    group = ""
    for row in rows[1:]:
        cells = [clean_cell(cell) for cell in row]
        # None (not "") in the first column means a merged cell: repeat the value from the row above.
        if row[0] is None:
            cells[0] = group
        group = cells[0]
        parts = [f"{name}: {cell}" if name else cell for name, cell in zip(header, cells) if cell]
        if len(parts) >= 2 and max(map(len, cells)) <= MAX_CELL:
            result.append("; ".join(parts) + ".")
    return result


def load_tables(path: Path) -> dict[int, str]:
    """Return page number -> table rows as text. A page that fails is skipped; its plain text is still used."""
    result: dict[int, str] = {}
    with pdfplumber.open(path) as pdf:
        for number, page in enumerate(pdf.pages, start=1):
            try:
                rows = [line for table in page.extract_tables() for line in format_table(table)]
            except Exception:  # noqa: BLE001 - broken PDFs raise many error types
                logger.warning("No tables read from %s page %d", path.name, number)
                rows = []
            if rows:
                result[number] = "\n".join(rows)
            page.close()  # frees the page; long PDFs would otherwise fill the memory
    return result
