"""Render the cross-graph results documents to self-contained HTML.

The conversion is :mod:`okn_benchmark.mdhtml` and the link rules are
:mod:`okn_benchmark.site`, both shared with the two sibling studies and with
``build_readme_html.py``. This script only declares which documents to convert.

The markdown remains the source. Rebuild after editing it:

    uv run python results-cross/build_html.py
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
    print(f"  wrote results-cross/{out.name}  ({len(text) // 1024} KB, self-contained)")


#: Landing page for the published site. Pages serves the repository root, and
#: without an index a visitor to the site root gets a 404 rather than the study.
_INDEX = """<h1>What is an MCP server's tooling worth, and to which model?</h1>
<p>Three models &mdash; Opus 5, Sonnet 5, Haiku 4.5 &mdash; each answering twelve records in each
of three corpora over the Proto-OKN federation, three attempts apiece:
<strong>540 recorded episodes</strong>. Each study is the control for the next, so they are best
read in this order.</p>

<h2><a href="results-single/SUMMARY.html">1. The single-graph floor</a></h2>
<p>Can a model query <em>one</em> knowledge graph correctly, with no join and no hierarchy in the
way? Opus answers 36 of 36; Haiku misses 14. That is what makes the other two studies readable:
a failure there is a failure at what that study adds, not at writing SPARQL.
(<a href="results-single/QUESTIONS.html">question by question</a>)</p>

<h2><a href="results-cross/SUMMARY.html">2. What the tooling is worth</a></h2>
<p>Twelve cross-graph joins under three tool conditions &mdash; the full toolkit with the graph
named, the graph withheld, and six tools withheld at the proxy. The only study with an ablation
axis, and so the only one that can price the server rather than the model.
(<a href="results-cross/QUESTIONS.html">question by question</a>)</p>

<h2><a href="results-ontology/SUMMARY.html">3. Unprompted ontology expansion</a></h2>
<p>A scientist naming a disease category does not say &ldquo;and its subtypes&rdquo;. Six questions
whose answers need a <code>subClassOf*</code> closure, each paired with a control that forbids the
expansion &mdash; so the same prompt measures discovery in one arm and obedience in the other.
(<a href="results-ontology/QUESTIONS.html">question by question</a>)</p>

<h2>The corpora</h2>
<p>Each study's questions, what makes one hard, and how to add another:
<a href="benchmarks-single/README.html">single-graph</a>,
<a href="benchmarks-cross/README.html">cross-graph</a>,
<a href="benchmarks-ontology/README.html">ontology</a>. How each study's figures are
built and read: <a href="results-single/README.html">single-graph</a>,
<a href="results-cross/README.html">cross-graph</a>,
<a href="results-ontology/README.html">ontology</a>. The harness itself is described in the
<a href="README.html">repository README</a>.</p>

<p>The harness, all three corpora and every recorded episode are in the
<a href="https://github.com/sbl-sdsc/mcp-proto-okn-benchmark">repository</a>.</p>
"""


def main() -> None:
    """Build an HTML copy of each results document, and the site index."""
    for name in DOCUMENTS:
        build(name)

    root = HERE.parent
    (root / ".nojekyll").write_text("")
    (root / "index.html").write_text(
        page("What is an MCP server's tooling worth, and to which model?", _INDEX),
        encoding="utf-8",
    )
    print("  wrote index.html and .nojekyll at the repository root")


if __name__ == "__main__":
    main()
