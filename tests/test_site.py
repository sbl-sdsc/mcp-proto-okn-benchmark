"""Link rewriting for the published site.

The three destinations a link can have are not interchangeable, and choosing the
wrong one fails silently — the page renders, the link is blue, and it 404s only
when someone clicks it. These pin each rule to the reason it exists.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from okn_benchmark import site
from okn_benchmark.mdhtml import convert

REPO_ROOT = Path(__file__).resolve().parent.parent


#: A miniature of this repository's layout. Named with corpora this project does
#: not have, so the tests prove the set is *discovered* rather than matching the
#: real directories by luck.
LAYOUT = (
    "README.md",
    "benchmarks-alpha/README.md",
    "benchmarks-beta/README.md",
    "results-alpha/README.md",
    "results-alpha/SUMMARY.md",
    "results-alpha/QUESTIONS.md",
    "results-beta/README.md",
    "results-beta/SUMMARY.md",
    "results-beta/QUESTIONS.md",
    "runs-opus-alpha/README.md",
    "runs-haiku-beta/README.md",
)


@pytest.fixture
def repo(tmp_path):
    """Two corpora, two studies, two runs roots, and one untwinned directory."""
    (tmp_path / "pyproject.toml").write_text("")
    for rel in LAYOUT:
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f"# {rel}\n")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "notes.md").write_text("# not twinned\n")
    return tmp_path


def test_the_document_set_is_discovered(repo):
    """A corpus added to the tree is picked up with no code change."""
    assert set(site.twinned(repo)) == {(repo / p).resolve() for p in LAYOUT}
    assert site.prose_readmes(repo)[0] == "README.md"
    assert "runs-opus-alpha/README.md" in site.run_readmes(repo)
    assert "results-beta/SUMMARY.md" in site.study_documents(repo)


def test_a_runs_root_without_a_report_is_skipped(repo):
    """`report` has not been run there yet; there is nothing to convert."""
    (repo / "runs-opus-gamma").mkdir()
    assert "runs-opus-gamma/README.md" not in site.run_readmes(repo)


def href(repo, doc: str, target: str) -> str:
    """The href a link to ``target`` written inside ``doc`` renders as."""
    link = site.link_for(repo / doc, root=repo)
    out = link("label", target)
    return out.split('href="', 1)[1].split('"', 1)[0]


def test_twinned_markdown_becomes_a_relative_html_link(repo):
    """A reader who lands on the site should stay on the site."""
    assert href(repo, "results-alpha/SUMMARY.md", "QUESTIONS.md") == "QUESTIONS.html"


def test_cross_directory_link_is_relative_not_an_unnormalised_url(repo):
    """The bug this module was extracted to fix.

    Gluing ``../results-cross/SUMMARY.md`` onto a directory URL produces
    ``blob/main/results-single/../results-cross/SUMMARY.md``, which github.com
    does not normalise — a dead link to a file that exists. Three of these were
    live on the published site.
    """
    got = href(repo, "results-beta/SUMMARY.md", "../results-alpha/SUMMARY.md")
    assert got == "../results-alpha/SUMMARY.html"
    assert ".." not in got.removeprefix("../")


def test_directory_with_a_readme_resolves_to_that_readme(repo):
    """Pages 404s a bare directory, but the site can answer for it."""
    assert href(repo, "README.md", "benchmarks-alpha") == "benchmarks-alpha/README.html"


def test_directory_without_a_readme_leaves_for_github(repo):
    assert href(repo, "README.md", "docs") == f"{site.REPO}/tree/main/docs"


def test_untwinned_markdown_leaves_for_github_fully_resolved(repo):
    """Pages serves .md as plain text, so it has to render on github.com."""
    got = href(repo, "results-alpha/SUMMARY.md", "../docs/notes.md")
    assert got == f"{site.REPO}/blob/main/docs/notes.md"
    assert ".." not in got


def test_anchors_survive_every_rewrite(repo):
    assert href(repo, "README.md", "results-alpha/SUMMARY.md#methods") == (
        "results-alpha/SUMMARY.html#methods"
    )
    assert href(repo, "README.md", "docs/notes.md#x").endswith("/docs/notes.md#x")


def test_assets_are_left_alone(repo):
    """Pages serves an SVG; opened directly it is the figure at full size."""
    for target in ("outcome-by-model.svg", "figure.png", "rdkg_cross.rq"):
        assert href(repo, "results-alpha/README.md", target) == target


def test_absolute_and_bare_anchors_are_untouched(repo):
    for target in ("https://example.org/x", "mailto:a@b.c", "#section"):
        assert href(repo, "README.md", target) == target


def test_this_repository_is_covered_end_to_end():
    """Every README on disk here is one the site builder will convert."""
    found = set(site.prose_readmes(REPO_ROOT)) | set(site.run_readmes(REPO_ROOT))
    on_disk = {"README.md"} | {
        str(p.relative_to(REPO_ROOT))
        for p in REPO_ROOT.glob("*/README.md")
        if p.parent.name.startswith(("benchmarks-", "results-", "runs-"))
    }
    assert found == on_disk


def test_convert_uses_the_link_function(repo):
    """The converter must route every link through the rule, not just some."""
    md = "See [one](QUESTIONS.md) and [two](../docs/notes.md).\n"
    out = convert(md, link=site.link_for(repo / "results-alpha/SUMMARY.md", root=repo))
    assert 'href="QUESTIONS.html"' in out
    assert f'href="{site.REPO}/blob/main/docs/notes.md"' in out
