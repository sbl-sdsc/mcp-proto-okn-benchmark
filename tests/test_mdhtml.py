"""The markdown subset these documents are written in.

This is deliberately not a general parser, so the tests are about the specific
constructs the repository uses and the specific ways a naive converter gets them
wrong — each of which produced a wrong published page at some point.
"""

from __future__ import annotations

import pytest

from okn_benchmark.mdhtml import convert, page, svg_for, title_of

PLAIN = "https://example.org"


def link(label: str, target: str) -> str:
    return f'<a href="{target}">{label}</a>'


def html(md: str) -> str:
    return convert(md, link=link)


def test_emphasis_does_not_reach_inside_a_code_span():
    """The bug the stash-and-restore exists for.

    ``runs-*-cross/conditions/*.json`` has two asterisks, and reading them as
    italics silently deletes them from a path the reader is meant to copy.
    """
    out = html("See `runs-*-cross/conditions/*.json` for provenance.\n")
    assert "<code>runs-*-cross/conditions/*.json</code>" in out
    assert "<em>" not in out


def test_bold_and_italic_outside_code():
    out = html("**loud** and *quiet*\n")
    assert "<strong>loud</strong>" in out
    assert "<em>quiet</em>" in out


def test_a_fenced_block_keeps_its_newlines():
    """A shell script joined into a paragraph is no longer runnable."""
    out = html("```bash\nuv sync\nuv run okn-benchmark report x\n```\n")
    assert "<pre><code>uv sync\nuv run okn-benchmark report x</code></pre>" in out


def test_a_fenced_block_is_not_inline_substituted():
    out = html("```\n--repeat 3 **not bold** `not code`\n```\n")
    assert "<strong>" not in out
    assert "**not bold**" in out


def test_markup_in_prose_is_escaped():
    assert "&lt;script&gt;" in html("A <script> tag.\n")


def test_a_table_becomes_a_table_with_the_separator_row_dropped():
    out = html("| a | b |\n|---|---|\n| 1 | 2 |\n")
    assert out.count("<th>") == 2
    assert "<td>1</td><td>2</td>" in out
    assert "---" not in out


def test_headings_carry_their_level():
    out = html("# One\n\n## Two\n\n### Three\n")
    assert "<h1>One</h1>" in out and "<h2>Two</h2>" in out and "<h3>Three</h3>" in out


def test_a_list_item_wrapped_onto_a_second_line_stays_one_item():
    out = html("- first item\n  continued here\n- second\n")
    assert out.count("<li>") == 2
    assert "<li>first item continued here</li>" in out


def test_links_are_routed_through_the_link_function():
    assert html(f"[x]({PLAIN})\n") == f'<p><a href="{PLAIN}">x</a></p>'


def test_a_link_inside_a_table_cell_is_still_a_link():
    out = html(f"| a |\n|---|\n| [x]({PLAIN}) |\n")
    assert f'<td><a href="{PLAIN}">x</a></td>' in out


def test_a_badge_stays_a_remote_image_inside_its_link():
    """The one image that is not inlined: it reports live state, not a figure.

    Read as an ordinary link the whole construct comes out inside out — the
    ``![CI`` label anchored to the badge URL, the real target left as text.
    """
    out = html(f"[![CI]({PLAIN}/b.svg)]({PLAIN}/ci)\n")
    assert out == (
        f'<p><a href="{PLAIN}/ci"><img src="{PLAIN}/b.svg" alt="CI"></a></p>'
    )


def test_a_badge_target_is_routed_through_the_link_function():
    """A badge may point at a file in the repository, so the site rules apply."""
    out = convert(
        f"[![L]({PLAIN}/b.svg)](LICENSE)\n",
        link=lambda label, target: f'<a href="rewritten/{target}">{label}</a>',
    )
    assert 'href="rewritten/LICENSE"' in out


def test_a_figure_inlines_its_svg_and_takes_the_caption_that_follows(tmp_path):
    (tmp_path / "f.svg").write_text(
        '<?xml?><svg width="10" height="4" viewBox="0 0 10 4"/>'
    )
    out = convert(
        "![alt](f.png)\n\n> the caption\n",
        link=link,
        figure=lambda src: svg_for(src, beside=tmp_path),
    )
    assert "<figure>" in out and "</figure>" in out
    assert 'style="width:100%;height:auto"' in out
    assert 'width="10"' not in out and 'viewBox="0 0 10 4"' in out
    assert "<figcaption><p>the caption</p></figcaption>" in out


def test_a_figure_without_its_svg_is_an_error_not_a_hole(tmp_path):
    with pytest.raises(SystemExit):
        convert(
            "![alt](missing.png)\n",
            link=link,
            figure=lambda src: svg_for(src, beside=tmp_path),
        )


def test_an_image_in_a_document_that_should_have_none_is_an_error():
    with pytest.raises(SystemExit):
        html("![alt](f.png)\n")


def test_a_standalone_blockquote_is_a_blockquote():
    """The generated run reports quote the prompt this way.

    Without the branch the ">" was emitted literally, as text.
    """
    out = html("> the prompt text\n> continued on a second line\n")
    assert (
        out
        == "<blockquote><p>the prompt text continued on a second line</p></blockquote>"
    )
    assert "&gt;" not in out


def test_a_bare_marker_splits_a_blockquote_into_paragraphs():
    out = html("> first\n>\n> second\n")
    assert out == "<blockquote><p>first</p><p>second</p></blockquote>"


def test_an_indented_blockquote_is_still_a_blockquote():
    """SUMMARY.md nests one inside a list item.

    Matching only at column zero left its three F1 formulas as a single run-on
    paragraph with the ">" characters showing — live on the published page.
    """
    out = html("  > `precision` = matching rows \u00f7 rows returned\n")
    assert out.startswith("<blockquote>")
    assert "&gt;" not in out


def test_a_blockquote_after_a_figure_is_its_caption_not_a_quotation(tmp_path):
    (tmp_path / "f.svg").write_text('<svg viewBox="0 0 1 1"/>')
    out = convert(
        "![alt](f.png)\n\n> Figure 1. What it shows.\n",
        link=link,
        figure=lambda src: svg_for(src, beside=tmp_path),
    )
    assert "<figcaption><p>Figure 1. What it shows.</p></figcaption>" in out
    assert "<blockquote>" not in out


def test_title_is_the_first_h1_and_falls_back_when_there_is_none():
    assert title_of("# The Study\n\nbody\n", "x") == "The Study"
    assert title_of("no heading here\n", "fallback") == "fallback"


def test_title_strips_markup_a_browser_tab_cannot_render():
    """The corpus READMEs name themselves in code span, e.g. `benchmarks-cross`.

    Left in, the backticks showed literally in the tab of the published page.
    """
    assert title_of("# `benchmarks-cross` - questions\n", "x") == (
        "benchmarks-cross - questions"
    )
    assert title_of("# **Bold** and *italic*\n", "x") == "Bold and italic"


def test_page_is_self_contained_and_escapes_its_title():
    out = page("Tom's study", "<p>body</p>")
    assert out.startswith("<!doctype html>")
    assert "Tom&#x27;s study" in out
    assert "<style>" in out and "href=" not in out.split("<body>")[0]
