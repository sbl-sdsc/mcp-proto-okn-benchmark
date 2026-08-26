"""Render this repository's markdown to self-contained HTML.

Why this exists: a markdown file references its figures, and whether they appear
depends on how the reader's viewer resolves a relative path — which differs
between GitHub, editor previews and desktop markdown apps. This produces one
file with the figures *inside* it, so there is nothing left to resolve.

One image is deliberately *not* inlined: a status badge, whose whole point is
to report the live state of something outside this repository. Those stay remote,
so a badge is the one thing on these pages that needs the network.

The figures are inlined as SVG rather than as base64 PNG. Inline SVG is legal in
HTML (unlike markdown, where it is stripped), is a third of the size, stays sharp
at any zoom or print resolution, and keeps the per-square tooltips.

This is deliberately **not** a markdown parser. It handles only the constructs
these documents actually use; anything unhandled shows up in the rendered output
rather than failing silently, which is the safe direction. A general parser would
be a dependency, and the failure mode of a partial one that pretends to be
general is a document that renders wrong without saying so.

The markdown remains the source. The callers are ``results-*/build_html.py`` and
``build_readme_html.py``, which differ only in which documents they convert and
where a link that leaves the set should point.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable
from pathlib import Path

#: Inline constructs, applied to the text *outside* code spans. Code is lifted
#: out first and put back afterwards, because otherwise emphasis rewrites what it
#: contains — the asterisks in ``runs-*-cross/conditions/*.json`` were being read
#: as italics and silently deleted from a path a reader is meant to copy.
_INLINE = (
    (re.compile(r"\*\*([^*]+)\*\*"), r"<strong>\1</strong>"),
    (re.compile(r"(?<![\w*])\*([^*]+)\*(?![\w*])"), r"<em>\1</em>"),
)

_CODE = re.compile(r"`([^`]+)`")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_IMAGE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")

#: A status badge: a remote image wrapped in a link, ``[![alt](img)](href)``.
#: The only image this converter does not inline — see the module docstring.
_BADGE = re.compile(r"\[!\[([^\]]*)\]\((https?://[^)]+)\)\]\(([^)]+)\)")

#: ``(label, target) -> html``. Owned by the caller because where a link should
#: point depends on what that caller is publishing alongside the document.
LinkFn = Callable[[str, str], str]

#: ``src -> html``. Returns the figure named by an image reference, inlined.
FigureFn = Callable[[str], str]


def svg_for(src: str, *, beside: Path) -> str:
    """The figure named by an image reference, inlined and made responsive.

    ``src`` names a PNG (markdown links those, so the document stays portable
    into Word and PowerPoint); the SVG beside it is the source of truth and is
    what gets embedded. The recorded ``width``/``height`` are dropped so the
    figure scales to the column; ``viewBox`` carries the aspect ratio, so
    nothing is distorted.
    """
    path = beside / (Path(src).stem + ".svg")
    if not path.is_file():  # pragma: no cover - defensive
        raise SystemExit(f"no SVG beside {src}: expected {path}")
    body = path.read_text(encoding="utf-8")
    body = body[body.index("<svg") :]
    body = re.sub(r'\s(width|height)="\d+"', "", body, count=2)
    return body.replace("<svg", '<svg style="width:100%;height:auto"', 1)


def no_figures(src: str) -> str:  # pragma: no cover - defensive
    """Figure resolver for documents that are not supposed to have any."""
    raise SystemExit(f"unexpected image reference: {src}")


def inline(text: str, *, link: LinkFn) -> str:
    """Escape, then apply the inline constructs outside code spans."""
    out = html.escape(text, quote=False)
    spans: list[str] = []
    badges: list[str] = []

    def stash(m: re.Match[str]) -> str:
        spans.append(m.group(1))
        return f"\x00{len(spans) - 1}\x00"

    def badge(m: re.Match[str]) -> str:
        alt, src, target = m.groups()
        # the image is the anchor's label, so the caller's link rules still
        # decide where a badge points
        badges.append(link(f'<img src="{src}" alt="{alt}">', target))
        return f"\x01{len(badges) - 1}\x01"

    out = _CODE.sub(stash, out)
    out = _BADGE.sub(badge, out)
    out = _LINK.sub(lambda m: link(m.group(1), m.group(2)), out)
    for pattern, repl in _INLINE:
        out = pattern.sub(repl, out)
    for i, code in enumerate(spans):
        out = out.replace(f"\x00{i}\x00", f"<code>{code}</code>")
    for i, anchor in enumerate(badges):
        out = out.replace(f"\x01{i}\x01", anchor)
    return out


def _quote(lines: list[str], i: int) -> tuple[list[list[str]], int]:
    """The ``>`` block starting at ``i``, split into paragraphs.

    A bare ``>`` separates paragraphs within the block; joining the whole thing
    with spaces would run a long quotation together. Consecutive quoted lines do
    join, which is what markdown does with them everywhere else.

    The marker may be indented — ``SUMMARY.md`` nests one inside a list item, and
    matching only at column zero left its three F1 formulas as a single run-on
    paragraph with the ``>`` characters showing.
    """
    paras: list[list[str]] = [[]]
    while i < len(lines) and lines[i].lstrip().startswith(">"):
        text = lines[i].lstrip().lstrip(">").strip()
        if text:
            paras[-1].append(text)
        elif paras[-1]:
            paras.append([])
        i += 1
    return [p for p in paras if p], i


def convert(md: str, *, link: LinkFn, figure: FigureFn = no_figures) -> str:
    """Markdown to HTML, one block at a time."""
    out: list[str] = []
    lines = md.splitlines()
    i = 0

    def ln(text: str) -> str:
        return inline(text, link=link)

    def paras(blocks: list[list[str]]) -> str:
        return "".join(f"<p>{ln(' '.join(p))}</p>" for p in blocks)

    while i < len(lines):
        line = lines[i]

        if not line.strip():
            i += 1
        elif line.startswith("```"):
            # a fenced block is verbatim: no inline substitution, and newlines
            # are load-bearing — a shell script joined into a paragraph is no
            # longer runnable, which is the whole point of printing it
            i += 1
            body = []
            while i < len(lines) and not lines[i].startswith("```"):
                body.append(html.escape(lines[i], quote=False))
                i += 1
            i += 1  # closing fence
            out.append("<pre><code>" + "\n".join(body) + "</code></pre>")
        elif line.startswith("!["):
            # a figure, plus the blockquote caption that follows it
            src = _IMAGE.match(line).group(1)  # type: ignore[union-attr]
            out.append(f"<figure>\n{figure(src)}")
            i += 1
            while i < len(lines) and not lines[i].strip():
                i += 1
            if i < len(lines) and lines[i].startswith(">"):
                blocks, i = _quote(lines, i)
                out.append(f"<figcaption>{paras(blocks)}</figcaption>")
            out.append("</figure>")
        elif line.lstrip().startswith(">"):
            blocks, i = _quote(lines, i)
            out.append(f"<blockquote>{paras(blocks)}</blockquote>")
        elif line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            out.append(f"<h{level}>{ln(line[level:].strip())}</h{level}>")
            i += 1
        elif line.startswith("---") and set(line.strip()) == {"-"}:
            out.append("<hr>")
            i += 1
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip("|").split("|")])
                i += 1
            head, body_rows = rows[0], rows[2:] if len(rows) > 2 else []
            out.append("<table><thead><tr>")
            out += [f"<th>{ln(c)}</th>" for c in head]
            out.append("</tr></thead><tbody>")
            for row in body_rows:
                out.append("<tr>" + "".join(f"<td>{ln(c)}</td>" for c in row) + "</tr>")
            out.append("</tbody></table>")
        elif line.startswith("- "):
            out.append("<ul>")
            while i < len(lines) and (
                lines[i].startswith("- ") or lines[i].startswith("  ")
            ):
                item = [lines[i].lstrip("- ").strip()]
                i += 1
                while i < len(lines) and lines[i].startswith("  "):
                    item.append(lines[i].strip())
                    i += 1
                out.append(f"<li>{ln(' '.join(item))}</li>")
            out.append("</ul>")
        else:
            para = []
            while i < len(lines) and lines[i].strip() and lines[i][0] not in "|#!->":
                para.append(lines[i].strip())
                i += 1
            if para:
                out.append(f"<p>{ln(' '.join(para))}</p>")
            else:  # a line we do not model; emit it rather than lose it
                out.append(f"<p>{ln(line)}</p>")
                i += 1
    return "\n".join(out)


CSS = """
:root { --ink:#0b0b0b; --muted:#52514e; --rule:#e1e0d9; --surface:#fcfcfb; }
* { box-sizing: border-box; }
body { margin:0 auto; padding:40px 24px 80px; max-width:1080px; background:#fff;
  color:var(--ink); font:16px/1.65 system-ui,-apple-system,Segoe UI,sans-serif; }
h1 { font-size:2rem; line-height:1.2; margin:0 0 1rem; text-wrap:balance; }
h2 { font-size:1.4rem; margin:3rem 0 .75rem; padding-top:.5rem; }
h3 { font-size:1.1rem; margin:2rem 0 .5rem; }
p { margin:0 0 1rem; }
hr { border:0; border-top:1px solid var(--rule); margin:2.5rem 0; }
a { color:#1c5cab; }
code { font:0.9em ui-monospace,Menlo,monospace; background:#f4f3ef;
  padding:.1em .35em; border-radius:3px; }
pre { background:#f7f6f2; border:1px solid var(--rule); border-radius:4px;
  padding:.9rem 1rem; overflow-x:auto; margin:0 0 1.25rem; }
pre code { background:none; padding:0; font-size:.82rem; line-height:1.5;
  white-space:pre; }
figure { margin:1.5rem 0 2rem; }
figure svg { display:block; border:1px solid var(--rule); border-radius:4px;
  background:var(--surface); }
figcaption { color:var(--muted); font-size:.875rem; line-height:1.55; margin-top:.7rem; }
figcaption p { margin:0 0 .55rem; }
figcaption p:last-child { margin-bottom:0; }
blockquote { margin:0 0 1.25rem; padding:.1rem 0 .1rem 1rem;
  border-left:3px solid var(--rule); color:var(--muted); }
blockquote p:last-child { margin-bottom:0; }
table { border-collapse:collapse; margin:0 0 1.5rem; font-size:.9rem;
  font-variant-numeric:tabular-nums; display:block; overflow-x:auto; }
th,td { border-bottom:1px solid var(--rule); padding:.45rem .8rem; text-align:left;
  white-space:nowrap; }
th { font-weight:600; border-bottom:1.5px solid #c3c2b7; }
ul { margin:0 0 1rem; padding-left:1.3rem; }
li { margin:0 0 .4rem; }
@media print { body { max-width:none; padding:0; } figure { break-inside:avoid; } }
"""


def page(title: str, body: str) -> str:
    """One self-contained HTML document: no external stylesheet, no assets."""
    return (
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f"<title>{html.escape(title)}</title>\n<style>{CSS}</style>\n</head>\n"
        f"<body>\n{body}\n</body>\n</html>\n"
    )


#: Inline markers to strip from a heading before it becomes a ``<title>``.
#: A browser tab has no formatting to apply them to, so ``\`benchmarks-cross\```
#: renders as literal backticks rather than as code.
_TITLE_MARKUP = re.compile(r"[`*_]")


def title_of(md: str, fallback: str) -> str:
    """A document's first H1, stripped of markup, for its ``<title>``."""
    for line in md.splitlines():
        if line.startswith("# "):
            return _TITLE_MARKUP.sub("", line[2:]).strip()
    return fallback
