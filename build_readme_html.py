"""Render every hand-written README to self-contained HTML.

    uv run python build_readme_html.py

GitHub renders a `README.md` when you browse to its directory; GitHub Pages does
not — it serves the raw markdown as plain text. So the seven prose READMEs that
explain this repository are readable on github.com and unreadable on the
published site, which is where the figures actually render. This closes that gap.

The conversion is :mod:`okn_benchmark.mdhtml` and the link rules are
:mod:`okn_benchmark.site`, both shared with the three ``results-*/build_html.py``.
This script only declares which documents to convert.

Sixteen documents are converted: the seven prose READMEs, and the nine generated
per-root reports in ``runs-*/``.

The nine are **generated** — ``okn-benchmark report`` writes them from the
recorded episodes — so their HTML is a copy of a copy and goes stale the moment a
root is re-run or rescored. Two things keep that honest. ``--check`` re-derives
every page and fails if one is out of date, which is what CI should run; and this
script regenerates all sixteen every time, so the fix is always to run it again
rather than to edit a page. After any ``run``, ``rescore`` or ``report``, refresh
the markdown first and this second:

    okn-benchmark report runs-opus-cross --markdown runs-opus-cross/README.md
    uv run python build_readme_html.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from okn_benchmark.mdhtml import convert, page, title_of  # noqa: E402
from okn_benchmark.site import link_for, prose_readmes, run_readmes  # noqa: E402


def build(name: str, *, check: bool = False) -> bool:
    """Render one README beside itself as HTML.

    With ``check``, write nothing and report whether the page on disk already
    matches what this would produce.
    """
    doc = ROOT / name
    md = doc.read_text(encoding="utf-8")
    body = convert(md, link=link_for(doc, root=ROOT))
    out = doc.with_suffix(".html")
    text = page(title_of(md, doc.parent.name), body)
    if check:
        current = out.read_text(encoding="utf-8") if out.is_file() else None
        return current == text
    out.write_text(text, encoding="utf-8")
    print(f"  wrote {out.relative_to(ROOT)}  ({len(text) // 1024} KB, self-contained)")
    return True


def main() -> None:
    """Build an HTML copy of every README, prose and generated alike."""
    check = "--check" in sys.argv[1:]
    names = (*prose_readmes(ROOT), *run_readmes(ROOT))
    stale = [name for name in names if not build(name, check=check)]
    if stale:
        raise SystemExit(
            "out of date, run `uv run python build_readme_html.py`:\n  "
            + "\n  ".join(stale)
        )


if __name__ == "__main__":
    main()
