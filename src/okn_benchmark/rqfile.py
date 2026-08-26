"""Parse a benchmark ``.rq`` file into its prompt, its tags, and its answer key.

A benchmark file is a SPARQL query preceded by a ``#+`` header block::

    #+ summary: Among places in New Mexico with a recorded total population of
    #+          at least 5,000, return the 10 with the highest age-adjusted
    #+          prevalence of chronic obstructive pulmonary disease.
    #+ tags:
    #+   - spoke-okn

    PREFIX ...
    SELECT ...

The ``summary`` is the **prompt** handed to the agent under test; the query body
is the **answer key**. Both matter exactly as written, so parsing is deliberately
literal: no normalisation, no rewriting of the query.

Everything here is pure — no network, no filesystem beyond reading the file — so
it is fully unit-testable offline.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

#: ``#+ summary: ...`` — starts the summary block.
_SUMMARY_RE = re.compile(r"^#\+\s*summary:\s*(.*)$", re.IGNORECASE)
#: ``#+ tags:`` — starts the tag block, optionally with an inline ``[a, b]``.
_TAGS_RE = re.compile(r"^#\+\s*tags:\s*(.*)$", re.IGNORECASE)
#: ``#+   - spoke-okn`` — one tag item.
_TAG_ITEM_RE = re.compile(r"^#\+\s*-\s*(.+?)\s*$")
#: ``#+          continued text`` — a wrapped continuation of the current block.
_CONTINUATION_RE = re.compile(r"^#\+\s+(\S.*?)\s*$")
#: Any other ``#+ key: value`` directive we don't model.
_DIRECTIVE_RE = re.compile(r"^#\+\s*[A-Za-z_][A-Za-z0-9_-]*:\s")
#: ``#+ expect-empty: true`` — this key is *supposed* to return no rows.
_EXPECT_EMPTY_RE = re.compile(r"^#\+\s*expect-empty:\s*(\S+)", re.IGNORECASE)

#: The directive names this format actually models. A wrapped summary line whose
#: first word ends in a colon is far more likely to be prose than a new field, so
#: anything outside this set is reported rather than silently obeyed.
_KNOWN_DIRECTIVES = frozenset({"summary", "tags", "expect-empty"})

#: ``#+`` followed by something that is neither a space nor the end of the line —
#: ``#+.``, ``#+:``, ``#+-``. Close enough to a header line to look right, far
#: enough to stop matching :data:`_CONTINUATION_RE`.
_MALFORMED_MARKER_RE = re.compile(r"^#\+(?![\s]|$)")

#: The first word of a wrapped line, when it ends in a colon.
_LEADING_KEY_RE = re.compile(r"^#\+\s*([A-Za-z_][A-Za-z0-9_-]*):\s")

#: What a finished sentence ends with. A summary that stops anywhere else is the
#: signature of a truncation this module could not otherwise attribute.
_SENTENCE_END = (".", "?", "!", '"', "'", ")")


def header_problems(text: str) -> list[str]:
    r"""Malformed ``#+`` lines that silently truncate a record's prompt.

    Two shapes end the summary block with no error at all, and both have bitten
    this corpus in a single afternoon:

    * ``#+.         tell me which diseases`` — anything between ``#+`` and the
      space stops the line matching :data:`_CONTINUATION_RE`, so the wrap is
      dropped and everything after it with it.
    * ``#+          terms: the diseases it annotates`` — a wrapped line whose
      first word ends in a colon matches :data:`_DIRECTIVE_RE`, reads as a new
      field, and ends the summary.

    Neither is detectable downstream. The record still parses, still runs, and
    still scores — against a prompt that stops mid-sentence, which measures
    nothing. `selfcheck` refuses a corpus with any of these rather than let a
    run spend model time on a truncated question.

    >>> header_problems("#+ summary: one\n#+. two\nSELECT")
    ['line 2: `#+.` is not a continuation marker (needs `#+` then a space) — the summary stops at line 1']
    >>> header_problems("#+ summary: one\n#+  terms: two\nSELECT")
    ['line 2: wrapped line starts with `terms:`, read as a new directive — the summary stops at line 1']
    >>> header_problems("#+ summary: A full sentence.\n#+ tags:\n#+   - nde\nSELECT")
    []
    """
    problems: list[str] = []
    block: str | None = None
    last_summary_line = 0

    for n, line in enumerate(text.splitlines(), start=1):
        if _SUMMARY_RE.match(line):
            block, last_summary_line = "summary", n
            continue
        if _TAGS_RE.match(line):
            block = "tags"
            continue
        if block == "tags" and _TAG_ITEM_RE.match(line):
            continue

        if line.startswith("#+"):
            if _MALFORMED_MARKER_RE.match(line):
                marker = re.match(r"^#\+\S*", line).group(0)  # type: ignore[union-attr]
                if block == "summary":
                    problems.append(
                        f"line {n}: `{marker}` is not a continuation marker "
                        f"(needs `#+` then a space) — the summary stops at line "
                        f"{last_summary_line}"
                    )
                block = None
                continue

            key = _LEADING_KEY_RE.match(line)
            if key and key.group(1).lower() not in _KNOWN_DIRECTIVES:
                if block == "summary":
                    problems.append(
                        f"line {n}: wrapped line starts with `{key.group(1)}:`, read as a "
                        f"new directive — the summary stops at line {last_summary_line}"
                    )
                block = None
                continue

            if _CONTINUATION_RE.match(line) and block == "summary":
                last_summary_line = n
                continue
            block = None
            continue

        if line.strip():
            break  # SPARQL body starts here

    summary = parse_rq(text)[0]
    if summary and not summary.endswith(_SENTENCE_END) and not problems:
        problems.append(
            f"summary ends mid-sentence ({summary[-40:]!r}) — check for a dropped "
            "`#+` continuation line"
        )
    return problems


@dataclass(frozen=True)
class RqRecord:
    """One benchmark item: a prompt, the KGs it targets, and its answer key."""

    #: Stable identifier — the file stem (e.g. ``spoke-okn_hard``).
    id: str
    #: Absolute path the record was read from.
    path: Path
    #: The ``#+ summary:`` prose. This *is* the prompt shown to the agent.
    summary: str
    #: KG shortnames from ``#+ tags:``, used verbatim.
    tags: list[str]
    #: The SPARQL answer key, header stripped.
    sparql: str
    #: Difficulty tier, discovered from the filename (see :func:`tier_of`).
    tier: str | None
    #: Whether this key is *meant* to return no rows (``#+ expect-empty: true``).
    #:
    #: An empty answer key is normally a broken one, and is rejected as such —
    #: an agent that returns nothing would otherwise match it perfectly for the
    #: wrong reason. A record that genuinely asks something with no answer has to
    #: say so here, so the rejection still catches every key that came back empty
    #: by accident. Declaring it also inverts the check: a key marked
    #: ``expect-empty`` that DOES return rows is itself an error.
    expect_empty: bool = False


def tier_of(stem: str) -> str | None:
    """Return the tier encoded in a filename stem, or ``None`` if it has none.

    The tier is whatever follows the **last** underscore: ``spoke-okn_hard`` →
    ``"hard"``. Splitting on the last underscore is safe because OKN shortnames
    use hyphens and never underscores (``gene-expression-atlas-okn``,
    ``oard-kg``, ``biobricks-aopwiki``).

    Tiers are deliberately an open set — they are discovered from whatever files
    a corpus happens to contain, never enumerated here. Dropping in a
    ``spoke-okn_medium.rq`` must work with no code change.
    """
    head, sep, tail = stem.rpartition("_")
    if not sep or not head or not tail:
        return None
    return tail


def expects_empty(text: str) -> bool:
    """Does this record declare ``#+ expect-empty: true``?

    Read separately from :func:`parse_rq` rather than widening its return type:
    the directive is a property of the *key*, not of the prompt, and every other
    caller of ``parse_rq`` wants the prompt.
    """
    for line in text.splitlines():
        m = _EXPECT_EMPTY_RE.match(line)
        if m:
            return m.group(1).strip().lower() in ("true", "yes", "1")
        if line.strip() and not line.startswith("#+"):
            break  # header is over
    return False


def parse_rq(text: str) -> tuple[str, list[str], str]:
    """Split a ``.rq`` file into ``(summary, tags, sparql-body)``.

    Header lines are stripped from the body. A file with no header yields an
    empty summary, no tags, and the whole text as the body.

    Wrapped header lines are joined with a single space, so a summary split
    across several ``#+`` lines reads as one paragraph. Getting this wrong
    truncates the prompt mid-sentence and silently changes what is being asked,
    so it is covered by tests.
    """
    summary_parts: list[str] = []
    tags: list[str] = []
    body_lines: list[str] = []
    block: str | None = None  # "summary" | "tags" | None
    header_done = False

    for line in text.splitlines():
        if not header_done:
            m = _SUMMARY_RE.match(line)
            if m:
                summary_parts.append(m.group(1).strip())
                block = "summary"
                continue

            m = _TAGS_RE.match(line)
            if m:
                inline = m.group(1).strip()
                if inline:  # rare ``tags: [a, b]`` inline form
                    tags.extend(_split_inline_tags(inline))
                block = "tags"
                continue

            if block == "tags":
                m = _TAG_ITEM_RE.match(line)
                if m:
                    tags.append(m.group(1).strip())
                    continue

            if line.startswith("#+"):
                m = _CONTINUATION_RE.match(line)
                # A wrapped line continues the block it belongs to — but a line
                # that is itself a ``key:`` directive starts something new and
                # must not be swallowed into the summary.
                if m and block == "summary" and not _DIRECTIVE_RE.match(line):
                    summary_parts.append(m.group(1))
                    continue
                # Some other ``#+`` directive we don't model — skip it.
                block = None
                continue

            # First non-header line: the SPARQL body starts here.
            header_done = True
        body_lines.append(line)

    summary = " ".join(p for p in summary_parts if p).strip()
    return summary, tags, "\n".join(body_lines).strip()


def _split_inline_tags(value: str) -> list[str]:
    value = value.strip().lstrip("[").rstrip("]")
    return [t.strip().strip("'\"") for t in value.split(",") if t.strip()]


def read_rq(path: Path) -> RqRecord:
    """Read and parse one ``.rq`` file into an :class:`RqRecord`."""
    text = path.read_text(encoding="utf-8")
    summary, tags, sparql = parse_rq(text)
    return RqRecord(
        id=path.stem,
        path=path.resolve(),
        summary=summary,
        tags=tags,
        sparql=sparql,
        tier=tier_of(path.stem),
        expect_empty=expects_empty(text),
    )
