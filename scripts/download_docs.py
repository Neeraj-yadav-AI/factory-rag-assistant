"""Download the public PDFs listed in data/SOURCES.md into data/docs/. Standard library only.

    python scripts/download_docs.py
"""
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "data" / "SOURCES.md"
DOCS = ROOT / "data" / "docs"

# A table row like: | name.pdf | https://example.com/file.pdf |
# The name may not contain slashes, so a row can never write outside data/docs/.
ROW = re.compile(r"^\|\s*([\w.-]+\.pdf)\s*\|\s*(https://\S+)\s*\|\s*$", re.MULTILINE)
MAX_BYTES = 50 * 1024 * 1024


def parse_sources(markdown: str) -> list[tuple[str, str]]:
    """Return (file name, URL) for every document row."""
    return ROW.findall(markdown)


def download(url: str, target: Path) -> int:
    """Save one PDF and return its size in bytes."""
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (document downloader)"})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("file is larger than 50 MB")
    # Some sites answer with an HTML error page and status 200, so check the content itself.
    if not data.startswith(b"%PDF-"):
        raise ValueError("response is not a PDF")
    target.write_bytes(data)
    return len(data)


def main() -> int:
    DOCS.mkdir(parents=True, exist_ok=True)
    sources = parse_sources(SOURCES.read_text(encoding="utf-8"))
    failed = 0
    for name, url in sources:
        target = DOCS / name
        if target.exists():
            print(f"skip  {name} (already there)")
            continue
        try:
            size = download(url, target)
            print(f"ok    {name} ({size / 1024:.0f} KB)")
        except (OSError, ValueError) as exc:  # URLError and timeouts are OSErrors
            failed += 1
            print(f"FAIL  {name}: {exc}")
        time.sleep(0.5)  # be polite to the servers
    print(f"{len(sources) - failed} of {len(sources)} documents in {DOCS}")
    return 1 if failed or not sources else 0


if __name__ == "__main__":
    sys.exit(main())
