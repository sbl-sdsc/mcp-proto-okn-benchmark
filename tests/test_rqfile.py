import pytest

from okn_benchmark.rqfile import header_problems, parse_rq, read_rq, tier_of

MULTILINE = """\
#+ summary: Among places in New Mexico with a recorded total population of at least 5,000, return
#+          the 10 with the highest age-adjusted prevalence of chronic obstructive pulmonary
#+          disease, reported as a percentage.
#+ tags:
#+   - spoke-okn

PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?x WHERE { ?x rdfs:label "y" }
"""


def test_multiline_summary_is_joined_not_truncated():
    # Regression: the original parser skipped `#+` continuation lines, so a
    # wrapped summary silently became just its first line — truncating the
    # prompt mid-sentence and changing the question being asked.
    summary, tags, body = parse_rq(MULTILINE)
    assert summary == (
        "Among places in New Mexico with a recorded total population of at least 5,000, "
        "return the 10 with the highest age-adjusted prevalence of chronic obstructive "
        "pulmonary disease, reported as a percentage."
    )
    assert tags == ["spoke-okn"]
    assert body.startswith("PREFIX rdfs:")
    assert "#+" not in body


def test_single_line_summary():
    summary, tags, body = parse_rq(
        "#+ summary: List the names of chemical entities\n"
        "#+ tags:\n"
        "#+   - biobricks-ice\n"
        "\n"
        "SELECT * WHERE { ?s ?p ?o }\n"
    )
    assert summary == "List the names of chemical entities"
    assert tags == ["biobricks-ice"]
    assert body == "SELECT * WHERE { ?s ?p ?o }"


def test_inline_tag_list():
    _, tags, _ = parse_rq("#+ summary: x\n#+ tags: [a, b]\n\nASK {}\n")
    assert tags == ["a", "b"]


def test_multiple_tags():
    _, tags, _ = parse_rq(
        "#+ summary: x\n#+ tags:\n#+   - spoke-okn\n#+   - ubergraph\n\nASK {}\n"
    )
    assert tags == ["spoke-okn", "ubergraph"]


def test_tags_after_summary_do_not_leak_into_summary():
    summary, tags, _ = parse_rq(
        "#+ summary: first line\n#+          second line\n#+ tags:\n#+   - kg\n\nASK {}\n"
    )
    assert summary == "first line second line"
    assert tags == ["kg"]


def test_unknown_directive_ends_the_summary_block():
    # An unmodelled `#+ key: value` must not be swallowed into the summary.
    summary, _, _ = parse_rq("#+ summary: real summary\n#+ author: someone\n\nASK {}\n")
    assert summary == "real summary"


def test_no_header_yields_whole_text_as_body():
    summary, tags, body = parse_rq("SELECT * WHERE { ?s ?p ?o }\n")
    assert summary == ""
    assert tags == []
    assert body == "SELECT * WHERE { ?s ?p ?o }"


def test_comments_in_body_are_preserved():
    _, _, body = parse_rq(
        "#+ summary: x\n\nSELECT * WHERE {\n  # BFO_0000050 = part of\n  ?s ?p ?o\n}\n"
    )
    assert "# BFO_0000050 = part of" in body


@pytest.mark.parametrize(
    ("stem", "expected"),
    [
        ("spoke-okn_hard", "hard"),
        ("spoke-okn_simple", "simple"),
        ("gene-expression-atlas-okn_simple", "simple"),
        ("oard-kg_hard", "hard"),
        # An unseen tier must work with no code change.
        ("spoke-okn_medium", "medium"),
        # No underscore: no tier, always included.
        ("spoke-okn", None),
        # Degenerate forms must not produce an empty-string tier.
        ("_hard", None),
        ("spoke-okn_", None),
    ],
)
def test_tier_is_discovered_from_the_last_underscore(stem, expected):
    assert tier_of(stem) == expected


def test_read_rq_round_trip(tmp_path):
    p = tmp_path / "spoke-okn_hard.rq"
    p.write_text(MULTILINE, encoding="utf-8")
    rec = read_rq(p)
    assert rec.id == "spoke-okn_hard"
    assert rec.tier == "hard"
    assert rec.tags == ["spoke-okn"]
    assert rec.summary.startswith("Among places in New Mexico")
    assert rec.path == p.resolve()


# --- an answer key that is meant to be empty --------------------------------


def test_expect_empty_is_read_from_the_header():
    from okn_benchmark.rqfile import expects_empty

    assert expects_empty("#+ summary: x\n#+ expect-empty: true\n\nASK {}") is True
    assert expects_empty("#+ summary: x\n#+ expect-empty: TRUE\n\nASK {}") is True
    assert expects_empty("#+ summary: x\n#+ expect-empty: false\n\nASK {}") is False
    assert expects_empty("#+ summary: x\n\nASK {}") is False


def test_expect_empty_does_not_leak_into_the_prompt():
    # The directive describes the key, not the question. If it reached the
    # summary the agent would be told its answer is empty.
    summary, _, _ = parse_rq(
        "#+ summary: real summary\n#+ expect-empty: true\n\nASK {}\n"
    )
    assert summary == "real summary"


def test_a_directive_after_the_body_is_not_read_as_a_header():
    from okn_benchmark.rqfile import expects_empty

    assert expects_empty("#+ summary: x\n\nASK {}\n#+ expect-empty: true\n") is False


# --- header_problems -------------------------------------------------------
#
# Both shapes below silently truncate a prompt: the record parses, runs and
# scores against a question that stops mid-sentence. Each was found in a real
# record on 2026-08-23, which is why they are pinned here.


def test_malformed_marker_truncates_and_is_reported():
    """`#+.` stops matching the continuation regex, dropping the rest."""
    text = "#+ summary: I want the first part\n#+. and the second part\nSELECT 1"
    assert parse_rq(text)[0] == "I want the first part"  # the damage
    problems = header_problems(text)
    assert len(problems) == 1
    assert "`#+.`" in problems[0]
    assert "line 2" in problems[0]


def test_wrapped_line_that_looks_like_a_directive_is_reported():
    """A wrapped line whose first word ends in a colon reads as a new field."""
    text = "#+ summary: work from the catalogue with phenotype\n#+ terms: and its genes\nSELECT 1"
    assert parse_rq(text)[0] == "work from the catalogue with phenotype"  # the damage
    problems = header_problems(text)
    assert len(problems) == 1
    assert "`terms:`" in problems[0]


def test_known_directives_do_not_trip_the_guard():
    """`expect-empty:` and `tags:` are modelled, so they end the block legitimately."""
    text = (
        "#+ summary: a complete sentence.\n"
        "#+ tags:\n"
        "#+   - nde\n"
        "#+ expect-empty: true\n"
        "SELECT 1"
    )
    assert header_problems(text) == []


def test_wrapped_summary_over_several_lines_is_clean():
    text = (
        "#+ summary: one part\n"
        "#+          two part\n"
        "#+          three part.\n"
        "#+ tags:\n"
        "#+   - nde\n"
        "SELECT 1"
    )
    assert parse_rq(text)[0] == "one part two part three part."
    assert header_problems(text) == []


def test_summary_ending_mid_sentence_is_flagged():
    """The catch-all: a truncation this module cannot attribute to a line."""
    problems = header_problems("#+ summary: stops abruptly with no full stop\nSELECT 1")
    assert len(problems) == 1
    assert "mid-sentence" in problems[0]


def test_shipped_corpus_headers_are_all_clean():
    """Every record in the repo parses to a complete prompt."""
    from pathlib import Path

    bad = {}
    for d in ("benchmarks-cross", "benchmarks-ontology"):
        for rq in sorted(Path(d).glob("*.rq")):
            problems = header_problems(rq.read_text(encoding="utf-8"))
            if problems:
                bad[rq.name] = problems
    assert not bad, bad
