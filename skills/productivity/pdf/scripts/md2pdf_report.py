"""Render a Markdown report to PDF with fpdf2 — no pandoc/LaTeX needed.

Usage:
    python md2pdf_report.py report.md -o report.pdf [--title T] [--size 9]

Supports: H1-H4, pipe tables (header shading, per-cell wrapping, page-break aware),
bulleted/numbered lists, blockquotes, horizontal rules, bold/italic markers, inline links.

Pitfalls encoded here (do not remove):
  * core fonts are latin-1 -> transliterate em-dash, arrows, bullets, curly quotes
  * unbreakable tokens > width raise "Not enough horizontal space" -> pre-split URLs
  * x drifts after tables -> set_x(l_margin) + explicit width for every block
"""
import argparse
import re

from fpdf import FPDF

REPLACEMENTS = {
    "\u2014": "-", "\u2013": "-", "\u2192": "->", "\u2022": "-",
    "\u2248": "~", "\u00d7": "x", "\u2019": "'", "\u2018": "'",
    "\u201c": '"', "\u201d": '"', "\u2026": "...",
}


def sanitize(text):
    """Make text safe for a latin-1 core font and for multi_cell wrapping."""
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text)  # links -> text (url)
    text = text.replace("`", "").replace("**", "").replace("__", "")
    for src, dst in REPLACEMENTS.items():
        text = text.replace(src, dst)

    def split_long(match):
        tok = match.group(0)
        return " ".join(tok[i:i + 70] for i in range(0, len(tok), 70))

    text = re.sub(r"[^ ]{85,}", split_long, text)
    return text.encode("latin-1", "ignore").decode("latin-1")


def paragraph(pdf, text, size, style="", color=(30, 30, 30)):
    text = sanitize(text)
    if not text:
        return
    pdf.set_text_color(*color)
    pdf.set_font("Helvetica", style, size)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(pdf.w - pdf.l_margin - pdf.r_margin, size * 0.51,
                   text, new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0)


def heading(pdf, text, level):
    sizes = {1: (16, 9, (20, 40, 90)), 2: (13, 8, (26, 61, 124)),
             3: (11, 7, (60, 60, 60)), 4: (10, 6, (40, 40, 40))}
    size, height, color = sizes.get(level, sizes[4])
    text = sanitize(text)
    pdf.set_text_color(*color)
    pdf.set_font("Helvetica", "B", size)
    pdf.set_x(pdf.l_margin)
    pdf.cell(pdf.w - pdf.l_margin - pdf.r_margin, height, text,
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0)
    pdf.ln(1 if level <= 2 else 0.5)


def table(pdf, header, rows, cell_size=7.5):
    if not rows and not header:
        return
    ncols = max(len(header or []), max((len(r) for r in rows), default=0))
    if ncols == 0:
        return
    avail = pdf.w - pdf.l_margin - pdf.r_margin

    weights = []
    for c in range(ncols):
        longest = max(
            (len(sanitize(header[c])) if header and c < len(header) else 0),
            max((len(sanitize(r[c])) if c < len(r) else 0) for r in rows),
            4,
        )
        weights.append(min(longest, 120))
    total = sum(weights) or 1
    widths = [max(10.0, avail * w / total) for w in weights]

    for is_header, row in ([(True, header)] if header else []) + \
                          [(False, r) for r in rows]:
        pdf.set_font("Helvetica", "B" if is_header else "", cell_size)
        cells = [sanitize(row[c]) if c < len(row) else "" for c in range(ncols)]
        lines = []
        for c in range(ncols):
            try:
                wrapped = pdf.multi_cell(widths[c] - 2, 3.4, cells[c],
                                         dry_run=True, output="LINES")
                lines.append(max(1, len(wrapped)))
            except Exception:
                lines.append(max(1, int(len(cells[c]) / max(1, (widths[c] - 2) / 1.4))))
        row_h = max(lines) * 3.4 + 2.2
        if pdf.get_y() + row_h > pdf.h - pdf.b_margin:
            pdf.add_page()

        x0, y0 = pdf.l_margin, pdf.get_y()
        for c in range(ncols):
            pdf.set_xy(x0, y0)
            if is_header:
                pdf.set_fill_color(232, 238, 248)
                pdf.rect(x0, y0, widths[c], row_h, "F")
                pdf.set_xy(x0 + 1, y0 + 1)
                pdf.set_text_color(40, 60, 110)
                pdf.set_font("Helvetica", "B", cell_size)
            else:
                pdf.set_xy(x0 + 1, y0 + 1)
                pdf.set_text_color(30)
                pdf.set_font("Helvetica", "", cell_size)
            pdf.multi_cell(widths[c] - 2, 3.4, cells[c],
                           new_x="LMARGIN", new_y="NEXT")
            x0 += widths[c]
        pdf.set_y(y0 + row_h)


def render(md_path, pdf_path, title=None, body_size=9):
    class Doc(FPDF):
        def footer(self):
            self.set_y(-12)
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(130)
            self.cell(0, 8, f"Page {self.page_no()}/{{nb}}", align="C")
            self.set_text_color(0)

    pdf = Doc()
    pdf.set_auto_page_break(True, margin=14)
    pdf.alias_nb_pages()
    pdf.add_page()
    if title:
        heading(pdf, title, 1)

    lines = open(md_path, encoding="utf-8").read().split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
            continue

        if line.lstrip().startswith("|"):
            block, j = [], i
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                block.append(lines[j].strip().strip("|"))
                j += 1

            def is_sep(row):
                cells = [c for c in (x.strip() for x in row.split("|")) if c]
                return bool(cells) and all(re.match(r"^:?-+:?$", c) for c in cells)

            header, rows = None, []
            for row in block:
                if is_sep(row):
                    continue
                cells = [c.strip() for c in row.split("|")]
                if header is None:
                    header = cells
                else:
                    rows.append(cells)
            table(pdf, header, rows, cell_size=min(7.5, body_size - 1.5))
            pdf.ln(1)
            i = j
            continue

        match = re.match(r"^(#{1,4})\s+(.*)", line)
        if match:
            heading(pdf, match.group(2), len(match.group(1)))
            i += 1
            continue

        if re.match(r"^---\s*$", line) or re.match(r"^\*\*\*\s*$", line):
            pdf.set_draw_color(170)
            y = pdf.get_y()
            pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
            pdf.ln(3)
            i += 1
            continue

        if line.lstrip().startswith("> "):
            paragraph(pdf, line.lstrip()[2:], body_size, style="I", color=(90, 90, 90))
            i += 1
            continue

        numbered = re.match(r"^\s*(\d+)\.\s+(.*)", line)
        if numbered:
            paragraph(pdf, f"{numbered.group(1)}. " + numbered.group(2), body_size)
            i += 1
            continue

        bullet = re.match(r"^\s*[-*]\s+(.*)", line)
        if bullet:
            paragraph(pdf, "- " + bullet.group(1), body_size)
            i += 1
            continue

        paragraph(pdf, line, body_size)
        i += 1

    pdf.output(pdf_path)
    return pdf_path


def main():
    ap = argparse.ArgumentParser(description="Render a Markdown report to PDF.")
    ap.add_argument("md")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--title", help="optional title prepended to the document")
    ap.add_argument("--size", type=float, default=9, help="body font size (default 9)")
    args = ap.parse_args()
    out = render(args.md, args.out, args.title, args.size)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
