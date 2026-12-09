"""Load PDF / DOCX / CSV files into 'units' (text + location) that chunking turns into chunks."""
from __future__ import annotations
import csv, re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Unit:
    text: str
    page: int            # PDF page | DOCX pseudo-page | CSV row number
    loc: str             # human label used in citations: "p.4" or "row 12"
    heading: str = ""


class LoadError(Exception):
    pass


def load_file(path: Path, humanize: bool = True) -> tuple[list[Unit], str]:
    """Return (units, doc_title)."""
    ext = path.suffix.lower()
    try:
        if ext == ".pdf": return _load_pdf(path)
        if ext == ".docx": return _load_docx(path)
        if ext == ".csv": return _load_csv(path, humanize)
    except Exception as e:  # corrupt / unreadable -> caller records as skipped
        raise LoadError(f"{type(e).__name__}: {e}") from e
    raise LoadError(f"unsupported extension {ext}")


def _load_pdf(path: Path):
    from collections import Counter
    from pypdf import PdfReader
    r = PdfReader(str(path))
    title = (r.metadata.title if r.metadata and r.metadata.title else path.stem)
    pages = [[ln.strip() for ln in (pg.extract_text() or "").splitlines() if ln.strip()] for pg in r.pages]
    # Running headers/footers: lines that repeat on most pages carry no information -> drop them.
    if len(pages) >= 2:
        freq = Counter(ln for pg in pages for ln in set(pg))
        pages = [[ln for ln in pg if freq[ln] < max(2, 0.6 * len(pages))] for pg in pages]
    units = []
    for i, lines in enumerate(pages, 1):
        heading = title
        if lines and len(lines[0]) < 90 and re.match(r"^\d+\.\s", lines[0]):   # numbered section title
            heading = f"{title} - {lines[0]}"; lines = lines[1:]
        text = _clean(" ".join(lines))
        if text:
            units.append(Unit(text=text, page=i, loc=f"p.{i}", heading=heading))
    return units, title


def _load_docx(path: Path):
    from docx import Document
    d = Document(str(path))
    title = d.core_properties.title or path.stem
    units, heading, buf, words = [], title, [], 0
    # DOCX has no fixed pages: emulate pages of ~350 words so citations have a page number.
    seen_words = 0

    def flush():
        nonlocal buf, words
        if buf:
            page = seen_words_at_flush() 
            units.append(Unit(text=_clean(" ".join(buf)), page=page, loc=f"p.{page}", heading=heading))
        buf, words = [], 0

    def seen_words_at_flush():
        return max(1, seen_words // 350 + 1)

    for para in d.paragraphs:
        t = para.text.strip()
        if not t:
            continue
        if para.style.name.startswith("Heading") or para.style.name == "Title":
            flush(); heading = t if para.style.name != "Title" else title
            if para.style.name == "Heading 1": buf = []
            continue
        buf.append(t); n = len(t.split()); words += n; seen_words += n
    flush()
    return units, title


def _fmt_value(key: str, v: str, humanize: bool) -> tuple[str, str]:
    label = key.replace("_", " ")
    if humanize:
        m = re.fullmatch(r"(.+)_usd(_m)?", key)
        if m and re.fullmatch(r"-?\d+(\.\d+)?", v):
            label = m.group(1).replace("_", " ")
            return label, (f"${float(v):,.1f} million" if m.group(2) else f"${float(v):,.0f}" if float(v).is_integer() else f"${float(v):,.2f}")
        if key.endswith("_pct") and re.fullmatch(r"-?\d+(\.\d+)?", v):
            return key[:-4].replace("_", " "), f"{v}%"
    return label, v


def _load_csv(path: Path, humanize: bool = True):
    units = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for i, row in enumerate(rows, 1):
        parts = "; ".join("%s: %s" % _fmt_value(k, str(v).strip(), humanize) for k, v in row.items() if v not in (None, ""))
        if parts:
            units.append(Unit(text=parts, page=i, loc=f"row {i}", heading=path.stem.replace("_", " ")))
    return units, path.stem.replace("_", " ")


def _clean(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip()
