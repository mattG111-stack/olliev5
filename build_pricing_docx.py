"""Generates PRICING_EXPLAINED.docx from PRICING_EXPLAINED.md.

Single source of truth: the .md file. Run after editing the markdown to
keep the docx in sync. Replaces the old build_pricing_docx.js which kept
a hand-maintained copy of the text and drifted out of date.
"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT


ROOT = Path(__file__).parent
SRC = ROOT / "PRICING_EXPLAINED.md"
DST = ROOT / "PRICING_EXPLAINED.docx"


def _set_style(doc: Document) -> None:
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)


_INLINE_BOLD = re.compile(r"\*\*([^*]+)\*\*")
_INLINE_ITALIC = re.compile(r"(?<!\*)\*([^*]+)\*(?!\*)")
_INLINE_CODE = re.compile(r"`([^`]+)`")
_INLINE_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


def add_inline_runs(paragraph, text: str) -> None:
    """Parse simple markdown inline tokens and add runs accordingly."""
    text = _INLINE_LINK.sub(r"\1", text)
    pos = 0
    tokens: list[tuple[int, int, str, str]] = []
    for m in _INLINE_BOLD.finditer(text):
        tokens.append((m.start(), m.end(), m.group(1), "bold"))
    for m in _INLINE_ITALIC.finditer(text):
        if not any(s <= m.start() < e for s, e, _, _ in tokens):
            tokens.append((m.start(), m.end(), m.group(1), "italic"))
    for m in _INLINE_CODE.finditer(text):
        if not any(s <= m.start() < e for s, e, _, _ in tokens):
            tokens.append((m.start(), m.end(), m.group(1), "code"))
    tokens.sort(key=lambda t: t[0])
    for start, end, inner, kind in tokens:
        if start > pos:
            paragraph.add_run(text[pos:start])
        run = paragraph.add_run(inner)
        if kind == "bold":
            run.bold = True
        elif kind == "italic":
            run.italic = True
        elif kind == "code":
            run.font.name = "Consolas"
        pos = end
    if pos < len(text):
        paragraph.add_run(text[pos:])


def parse_table_rows(lines: list[str], start: int) -> tuple[list[list[str]], int]:
    rows: list[list[str]] = []
    i = start
    while i < len(lines):
        line = lines[i].strip()
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip("|").split("|")]
        if all(re.match(r"^-+:?$|^:?-+$", c) for c in cells):
            i += 1
            continue
        rows.append(cells)
        i += 1
    return rows, i


def render(doc: Document, md: str) -> None:
    lines = md.splitlines()
    i = 0
    in_code_block = False
    code_buffer: list[str] = []
    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()
        if line.startswith("```"):
            if in_code_block:
                p = doc.add_paragraph()
                run = p.add_run("\n".join(code_buffer))
                run.font.name = "Consolas"
                run.font.size = Pt(9.5)
                code_buffer = []
                in_code_block = False
            else:
                in_code_block = True
            i += 1
            continue
        if in_code_block:
            code_buffer.append(raw)
            i += 1
            continue
        if not line.strip():
            i += 1
            continue
        if line.startswith("---") and not line.startswith("----"):
            doc.add_paragraph("")
            i += 1
            continue
        if line.startswith("# "):
            h = doc.add_heading(line[2:].strip(), level=0)
            h.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
            i += 1
            continue
        if line.startswith("## "):
            doc.add_heading(line[3:].strip(), level=1)
            i += 1
            continue
        if line.startswith("### "):
            doc.add_heading(line[4:].strip(), level=2)
            i += 1
            continue
        if line.startswith("|"):
            rows, end = parse_table_rows(lines, i)
            if rows:
                t = doc.add_table(rows=len(rows), cols=len(rows[0]))
                t.style = "Light Grid Accent 1"
                for r_idx, r in enumerate(rows):
                    cells = t.rows[r_idx].cells
                    for c_idx, val in enumerate(r):
                        if c_idx < len(cells):
                            cell = cells[c_idx]
                            cell.text = ""
                            p = cell.paragraphs[0]
                            add_inline_runs(p, val)
                            if r_idx == 0:
                                for run in p.runs:
                                    run.bold = True
            i = end
            continue
        if line.lstrip().startswith(("- ", "* ")):
            content = line.lstrip()[2:]
            p = doc.add_paragraph(style="List Bullet")
            add_inline_runs(p, content)
            i += 1
            continue
        m = re.match(r"^\d+\.\s+(.*)$", line)
        if m:
            p = doc.add_paragraph(style="List Number")
            add_inline_runs(p, m.group(1))
            i += 1
            continue
        p = doc.add_paragraph()
        add_inline_runs(p, line)
        i += 1


def main() -> None:
    md = SRC.read_text(encoding="utf-8")
    doc = Document()
    _set_style(doc)
    render(doc, md)
    doc.save(DST)
    size_kb = DST.stat().st_size / 1024
    print(f"wrote {DST.name} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
