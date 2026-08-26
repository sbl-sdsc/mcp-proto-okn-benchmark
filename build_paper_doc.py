"""Convert the manuscript markdown to formats Google Docs and Word accept.

    uv run python build_paper_doc.py path/to/manuscript.md
    uv run python build_paper_doc.py --tables path/to/manuscript.md

Writes ``v2.html`` and ``v2.rtf`` beside the input. With ``--tables``, also
writes one RTF per table (``manuscript-table1.rtf`` and so on), each holding that
table's caption and the table itself, for journals that want tables as separate
files or for pasting them into a document one at a time.

**Why not .docx.** macOS ``textutil`` can write .docx, but its writer emits no
table elements at all: every cell becomes its own paragraph and all four tables
are destroyed. Verified on this document, from both HTML and RTF input, 0
``<w:tbl>``. RTF is the highest-fidelity format available here without adding a
dependency, and both Google Docs and Word import it with tables intact.

**Why not the site CSS.** :func:`okn_benchmark.mdhtml.page` styles for the web,
where a wide table scrolls inside ``display: block; overflow-x: auto``. Pasted
into a word processor that becomes a table that will not lay out. The stylesheet
below is for a document instead: a serif face, ruled table cells, and no
viewport tricks.

The markdown remains the source; both outputs are derived and can be rebuilt.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from okn_benchmark.mdhtml import convert, title_of  # noqa: E402

#: Document styling, not web styling. Point sizes rather than rems, because a
#: word processor reads these as the imported document's actual type size.
CSS = """
body { font-family: Georgia, 'Times New Roman', serif; font-size: 11pt;
  line-height: 1.5; color: #000; margin: 0; }
h1 { font-size: 16pt; margin: 0 0 12pt; }
h2 { font-size: 13pt; margin: 20pt 0 8pt; }
h3 { font-size: 11.5pt; margin: 16pt 0 6pt; }
p { margin: 0 0 9pt; }
code { font-family: 'Courier New', monospace; font-size: 10pt; }
pre { font-family: 'Courier New', monospace; font-size: 9pt; margin: 0 0 9pt; }
blockquote { margin: 0 0 9pt 18pt; }
/* Ruled cells and a fixed layout: what a word processor expects, and what
   survives a paste into Google Docs as a real table rather than as text. */
table { border-collapse: collapse; margin: 0 0 12pt; font-size: 10pt; width: 100%; }
th, td { border: 0.5pt solid #666; padding: 3pt 6pt; text-align: left;
  vertical-align: top; }
th { font-weight: bold; }
ul { margin: 0 0 9pt; padding-left: 18pt; }
li { margin: 0 0 3pt; }
"""


def build(md_path: Path) -> tuple[Path, Path]:
    """Write the HTML and RTF beside ``md_path``; return both paths."""
    md = md_path.read_text(encoding="utf-8")
    body = convert(md, link=lambda label, target: f'<a href="{target}">{label}</a>')
    html = (
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{title_of(md, md_path.stem)}</title>\n"
        f"<style>{CSS}</style>\n</head>\n<body>\n{body}\n</body>\n</html>\n"
    )
    out_html = md_path.with_suffix(".html")
    out_html.write_text(html, encoding="utf-8")

    out_rtf = md_path.with_suffix(".rtf")
    subprocess.run(
        ["textutil", "-convert", "rtf", "-output", str(out_rtf), str(out_html)],
        check=True,
    )
    return out_html, out_rtf


def split_tables(md_path: Path) -> list[Path]:
    """One RTF per table, each with its caption, beside ``md_path``."""
    lines = md_path.read_text(encoding="utf-8").splitlines()
    out: list[Path] = []
    n = 0
    for i, line in enumerate(lines):
        if not re.match(r"^Table \d+\.", line):
            continue
        # caption runs to the blank line; the table runs from there to the next
        j = i
        while j < len(lines) and lines[j].strip():
            j += 1
        k = j
        while k < len(lines) and not lines[k].startswith("|"):
            k += 1
        end = k
        while end < len(lines) and lines[end].startswith("|"):
            end += 1
        n += 1
        block = "\n".join([*lines[i:j], "", *lines[k:end]]) + "\n"
        body = convert(block, link=lambda label, target: label)
        html = (
            '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            f"<title>Table {n}</title>\n<style>{CSS}</style>\n</head>\n"
            f"<body>\n{body}\n</body>\n</html>\n"
        )
        tmp = md_path.with_name(f"{md_path.stem}-table{n}.html")
        rtf = md_path.with_name(f"{md_path.stem}-table{n}.rtf")
        tmp.write_text(html, encoding="utf-8")
        subprocess.run(
            ["textutil", "-convert", "rtf", "-output", str(rtf), str(tmp)], check=True
        )
        tmp.unlink()
        out.append(rtf)
    return out


def main() -> None:
    """Convert each markdown file named on the command line."""
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    tables = "--tables" in sys.argv[1:]
    if not args:
        raise SystemExit("usage: build_paper_doc.py [--tables] <file.md> [...]")
    for name in args:
        src = Path(name).expanduser().resolve()
        html, rtf = build(src)
        written = [html, rtf, *(split_tables(src) if tables else [])]
        for p in written:
            print(f"  wrote {p}  ({p.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
