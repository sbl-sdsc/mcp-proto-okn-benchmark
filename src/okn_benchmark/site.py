"""Where a link in this repository's markdown should point once published.

GitHub Pages and github.com disagree about almost every relative link, so a
document that reads correctly in one is broken in the other:

- Pages serves a ``.md`` file as **plain text**. A relative link to one hands the
  reader raw markdown source.
- Pages answers **404** for a bare directory, which has no ``index.html``.
- github.com does not normalise ``..`` inside a blob path, so a URL built by
  gluing a relative target onto a directory URL — ``blob/main/results-single/../
  results-cross/SUMMARY.md`` — is a dead link even though the file exists.

That last one was live on the published site: three cross-study links in the
``SUMMARY.md`` documents pointed at URLs GitHub does not resolve.

One rule, applied everywhere, avoids all three: **resolve the target against the
filesystem first**, then decide. Anything with an HTML twin becomes a relative
link to that twin, so a reader who lands on the site stays on the site; anything
else leaves for github.com as a fully-resolved URL with no ``..`` left in it.

**The document set is discovered, not listed.** Naming the corpora here would
hardcode a tier name in ``src/``, which this repository forbids and CI enforces —
and it would mean a fourth corpus stays invisible to the site until someone
remembers to add it. The directory prefixes below are layout conventions, not
corpus names, so nothing here changes when a corpus is added.
"""

from __future__ import annotations

import os
from pathlib import Path

from .mdhtml import LinkFn

REPO = "https://github.com/sbl-sdsc/mcp-proto-okn-benchmark"

#: Directories holding a corpus and a study, in the order a reader meets them.
#: Prefixes only — what follows the hyphen is discovered.
PROSE_DIRS = ("benchmarks-", "results-")

#: Directories holding one model's recorded episodes for one corpus.
RUNS_DIR = "runs-"

#: The study write-ups that live beside a corpus's figures.
STUDY_DOCS = ("SUMMARY.md", "QUESTIONS.md")


def repo_root(start: Path) -> Path:
    """The repository root, found from any file inside it."""
    for candidate in (start, *start.parents):
        if (candidate / "pyproject.toml").is_file():
            return candidate
    raise SystemExit(f"not inside the repository: {start}")  # pragma: no cover


def _dirs(root: Path, prefix: str) -> list[Path]:
    return sorted(p for p in root.glob(f"{prefix}*") if p.is_dir())


def prose_readmes(root: Path) -> tuple[str, ...]:
    """The hand-written READMEs: the repository, then each corpus and study."""
    found = ["README.md"] if (root / "README.md").is_file() else []
    for prefix in PROSE_DIRS:
        found += [
            str((d / "README.md").relative_to(root))
            for d in _dirs(root, prefix)
            if (d / "README.md").is_file()
        ]
    return tuple(found)


def run_readmes(root: Path) -> tuple[str, ...]:
    """The generated per-root reports, one per model per corpus.

    Unlike :func:`prose_readmes` these are written by ``okn-benchmark report``,
    so their HTML is a copy of a copy — see ``build_readme_html.py --check``.
    """
    return tuple(
        str((d / "README.md").relative_to(root))
        for d in _dirs(root, RUNS_DIR)
        if (d / "README.md").is_file()
    )


def study_documents(root: Path) -> tuple[str, ...]:
    """The study write-ups, converted by ``results-*/build_html.py``."""
    return tuple(
        str((d / name).relative_to(root))
        for d in _dirs(root, PROSE_DIRS[1])
        for name in STUDY_DOCS
        if (d / name).is_file()
    )


def twinned(root: Path) -> frozenset[Path]:
    """Every markdown file in the repository that gets an HTML twin."""
    return frozenset(
        (root / p).resolve()
        for p in (*prose_readmes(root), *run_readmes(root), *study_documents(root))
    )


def link_for(doc: Path, *, root: Path | None = None) -> LinkFn:
    """A :data:`~okn_benchmark.mdhtml.LinkFn` for links written inside ``doc``."""
    doc = doc.resolve()
    root = (root or repo_root(doc.parent)).resolve()
    have_twin = twinned(root)

    def rewrite(target: str) -> str:
        if target.startswith(("http://", "https://", "mailto:", "#")):
            return target

        path, _, anchor = target.partition("#")
        anchor = f"#{anchor}" if anchor else ""
        resolved = (doc.parent / path).resolve()

        # A directory link means "go read that directory", and where it has a
        # README the site can answer that itself.
        if resolved.is_dir() and (resolved / "README.md").resolve() in have_twin:
            resolved = (resolved / "README.md").resolve()
        if resolved in have_twin:
            twin = resolved.with_suffix(".html")
            return os.path.relpath(twin, doc.parent) + anchor

        try:
            rel = resolved.relative_to(root)
        except ValueError:  # pragma: no cover - defensive
            return target
        if resolved.is_dir():
            return f"{REPO}/tree/main/{rel}"
        if path.endswith(".md"):
            return f"{REPO}/blob/main/{rel}{anchor}"
        # an asset Pages serves as-is: .svg, .png, .rq, .py, .sh
        return target

    def link(label: str, target: str) -> str:
        return f'<a href="{rewrite(target)}">{label}</a>'

    return link
