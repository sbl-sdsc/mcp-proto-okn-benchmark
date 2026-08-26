"""Render the ontology results documents to self-contained HTML.

The conversion is :mod:`okn_benchmark.mdhtml` and the link rules are
:mod:`okn_benchmark.site`, both shared with the two sibling studies and with
``build_readme_html.py``. This script only declares which documents to convert.

The markdown remains the source. Rebuild after editing it:

    uv run python results-ontology/build_html.py
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from okn_benchmark.mdhtml import convert, page, svg_for, title_of  # noqa: E402
from okn_benchmark.site import link_for  # noqa: E402

#: Every markdown document in this folder that gets a standalone HTML copy.
DOCUMENTS = ("SUMMARY.md", "QUESTIONS.md")


def build(name: str) -> None:
    """Render one document beside itself as HTML."""
    doc = HERE / name
    md = doc.read_text(encoding="utf-8")
    body = convert(
        md,
        link=link_for(doc),
        figure=lambda src: svg_for(src, beside=HERE),
    )
    out = doc.with_suffix(".html")
    text = page(title_of(md, doc.stem), body)
    out.write_text(text, encoding="utf-8")
    print(
        f"  wrote results-ontology/{out.name}  ({len(text) // 1024} KB, self-contained)"
    )


def main() -> None:
    """Build an HTML copy of each results document."""
    for name in DOCUMENTS:
        build(name)


if __name__ == "__main__":
    main()
