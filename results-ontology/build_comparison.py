"""Build the cross-model figures for the ontology corpus.

The sibling script in ``results-cross/`` draws the frozen 12-question cross-graph
corpus. This one draws the ontology corpus, whose three roots each hold a single
arm rather than three, so the grid is three rows instead of nine.

    uv run python results-ontology/build_comparison.py

Seven figures are built. The first two differ only in which questions they
cover:

``outcome-by-model.svg``
    all twelve records — the six questions and their six ``-exact``
    controls.
``outcome-by-model-unprompted.svg``
    the six records that ask the question a scientist would ask, with the
    ``-exact`` controls dropped. Those spell out the expansion the question
    is meant to elicit, so including them in a headline picture reads as six
    extra questions rather than as a calibration arm on six.

The other three are per-attempt measurements, each a heatmap over all twelve
records:

``server-time-by-model.svg``
    seconds spent inside the server.
``cost-by-model.svg``
    US dollars per attempt, read back from each attempt's ``agent.json`` —
    the condition JSON does not carry it.
``queries-by-model.svg``
    queries run per attempt.

The last two are affordability curves rather than grids — one per scarce
resource, ``budget-by-cost.svg`` and ``budget-by-server-time.svg``. A grid puts
one square per attempt and so cannot show a budget sweep, which is a continuous
axis rather than a condition.

The ``-exact`` controls come in two kinds, and the figure does not
distinguish them. Five key to *zero* rows, so blue means the agent correctly
answered "nothing satisfies the question" and grey means it invented rows. Only
``pankgraph-exact_hormonesecretion`` keys to a *non-empty* table — two rows —
where a broken agent scores 0 like any other wrong answer. Read a blue cell as
"obeyed the instruction", not as "returned nothing".

What the expansion is worth needs no arm of its own. It is the distance between
each pair of answer keys — fifteen rows against zero for the MONDO records,
fifteen against two for hormone secretion — which is fixed by the corpus before
any agent runs, and is a sentence of prose rather than a column.

The three measurement figures are NOT split the way the outcome pair is.
Whether a record is a control says nothing about what an attempt on it cost or
how long it spent in the server, so a second cut would divide the marks without
dividing anything the reader is asking about. Their ramps are anchored on the
corpus median and span all three models at once — a square's shade has to mean
the same thing in every band, or the figure is not a comparison.

Totals carry a leading >= when a row holds an attempt killed at the timeout: a
killed attempt's server time stopped early and its cost was never reported, so
the total understates, and it understates most in the rows that struggled
most.

Visual language is imported from :mod:`okn_benchmark.figure` rather than
re-chosen, so this figure sits beside the cross-corpus ones without the reader
having to relearn anything: same palette, same rungs, same hollow-means-never-
answered convention, same columns.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

CORPUS_TITLE = "Cross Graph Ontology Expansion"

from okn_benchmark.figure import (  # noqa: E402
    _OUTCOME_FILL,
    AXIS,
    INK,
    MUTED,
    RAMP,
    SURFACE,
    _deadlines,
    _domain,
    _grid,
    _heat,
    _median,
    _outcome,
    _queries,
    _ramp_legend,
    _server_s,
    _swatch_legend,
    budget_curve_svg,
    deadline_label,
    is_timeout,
    outcome_labels,
)
from okn_benchmark.report import (  # noqa: E402
    _display_key,
    load_conditions,
)

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent

#: The three runs, in capability order. Effort differs across them and is drawn
#: under the model name: it is a run-time setting, not a property of the model.
#: The Haiku sweep passed no `--effort` at all, so it ran at the CLI default and
#: is labelled "effort default" — NOT "unset", which names no real setting; the
#: flag accepts low/medium/high/xhigh/max and omitting it selects the default.
MODELS = (
    ("Opus 5", "runs-opus-ontology", "high"),
    ("Sonnet 5", "runs-sonnet-ontology", "medium"),
    ("Haiku 4.5", "runs-haiku-ontology", None),
)


def is_control(qid: str) -> bool:
    """The arm told to use the term literally, whose key is the unexpanded answer.

    The corpus names each pair `<kg>-expand_<tier>` / `<kg>-exact_<tier>`, echoing
    the one sentence that separates them: *"use the term exactly as I have given
    it — do not expand it"*. The two suffixes share no ending, so this stays a
    single test — a scheme like `-onto`/`-no-onto` would have matched BOTH arms
    here, because "…-no-onto".endswith("-onto") is true.

    The suffix is tested on the first underscore-delimited segment alone, never on
    the whole id, so a tier that happened to be called "exact" would not be
    mistaken for a control.

    >>> is_control("nde-exact_autoimmune"), is_control("nde-expand_autoimmune")
    (True, False)
    """
    return qid.split("_")[0].endswith("-exact")


def paired_order(qid: str) -> tuple[str, int, str]:
    """Column order: each question immediately followed by its own control.

    The corpus is six questions, each with an `-exact` twin that repeats the
    prompt with one sentence added. Alphabetically the twin still sorts BEFORE its
    question — `nde-exact_autoimmune` precedes `nde-expand_autoimmune` — so the
    default order scatters every pair and puts all six controls in a leading
    clump. Reading "did it expand, and did it obey" then means jumping halfway
    across the figure.

    Sorting on (tier, question-before-control) puts the two adjacent, so each
    pair reads as one unit and the eye compares the arm that matters.

    >>> [paired_order(q)[:2] for q in ("nde-exact_autoimmune", "nde-expand_autoimmune")]
    [('autoimmune', 1), ('autoimmune', 0)]
    """
    tier = qid.rsplit("_", 1)[-1]
    return (tier, 1 if is_control(qid) else 0, qid)


def questions(cell: dict[str, Any], keep: Any) -> list[dict[str, Any]]:
    """The cell's questions that ``keep`` admits, by record id."""
    return [q for q in cell.get("questions") or [] if keep(str(q.get("id") or ""))]


def cells(root: Path) -> list[dict[str, Any]]:
    """A root's conditions, in the order every table and legend shows them."""
    return sorted(load_conditions(root), key=lambda c: _display_key(c.get("meta", {})))


def arm_label(meta: dict[str, Any]) -> str:
    """The condition, without the model name that bands it.

    Effort is NOT carried here. It is a run-time setting of the model, not a
    property of the condition, so it is drawn as a second line under the model
    name in the band gutter — see :func:`okn_benchmark.figure._grid`. Keeping it
    out of this label is what lets every figure in every corpus band identically,
    including the cross-graph ones, whose arms differ by toolkit rather than by
    effort.
    """
    hint = "KG named" if meta.get("kg_hint") == "tags" else "KG not named"
    withheld = meta.get("disabled_tools") or []
    return hint + (f", −{len(withheld)} tools" if withheld else "")


def cost_of(root: Path, qid: str, arm: str, index: int) -> float | None:
    """What one attempt cost, or ``None`` when it stalled before reporting."""
    path = root / f"{qid}_results" / arm / f"attempt-{index}" / "agent.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8")).get("total_cost_usd")
    except (OSError, ValueError):
        return None
    return float(value) if isinstance(value, int | float) and value > 0 else None


def rows_for(
    cell_of: Any, keep: Any
) -> list[tuple[tuple[str, str], dict[str, list[Any]]]]:
    """One banded row per model, over the questions ``keep`` admits.

    ``cell_of`` is handed the root, condition directory and 1-based attempt
    index as well as the attempt itself, because cost is not carried in the
    condition JSON — it has to be read back from each attempt's ``agent.json``.
    """
    rows = []
    for label, root, effort in MODELS:
        for c in cells(ROOT / root):
            arm = str(c.get("_dir"))
            per: dict[str, list[Any]] = {}
            for q in questions(c, keep):
                qid = str(q.get("id") or "")
                if not qid:
                    continue
                name = f"{label} · {arm_label(c['meta'])}"
                per[qid] = [
                    cell_of(a, qid, name, ROOT / root, arm, i + 1)
                    for i, a in enumerate(q.get("attempts") or [])
                ]
            band = f"{label}\neffort {effort}" if effort else f"{label}\neffort default"
            rows.append(((band, arm_label(c["meta"])), per))
    return rows


def totals_for(get: Any, fmt: Any, keep: Any) -> list[str]:
    """One summed total per row, in the order :func:`rows_for` builds them.

    Marked with a leading >= when the row holds an attempt killed at the
    timeout: a killed attempt's server time stopped early and its cost was never
    reported, so either total understates, and it understates most in the rows
    that struggled most.
    """
    out = []
    for _, root, _ in MODELS:
        for c in cells(ROOT / root):
            arm = str(c.get("_dir"))
            total, bounded = 0.0, False
            for q in questions(c, keep):
                for i, a in enumerate(q.get("attempts") or []):
                    v = get(a, str(q.get("id") or ""), ROOT / root, arm, i + 1)
                    if v is None or is_timeout(a):
                        bounded = True
                    if v is not None:
                        total += v
            out.append(("\u2265" if bounded else "") + fmt(total))
    return out


def every_value(get: Any, keep: Any) -> list[float]:
    """Every measured value across all three models.

    The ramp has to span all of them, or a square's shade would mean something
    different in each band and the figure would not be a comparison at all.
    """
    out = []
    for _, root, _ in MODELS:
        for c in cells(ROOT / root):
            arm = str(c.get("_dir"))
            for q in questions(c, keep):
                for i, a in enumerate(q.get("attempts") or []):
                    v = get(a, str(q.get("id") or ""), ROOT / root, arm, i + 1)
                    if v is not None:
                        out.append(v)
    return out


def exact_totals(keep: Any) -> list[str]:
    """Exact attempts per row.

    A tally, not a sum, so it carries no >= mark: a killed attempt is definitively
    not exact, which makes the count exact even where summed quantities would be
    only lower bounds.
    """
    out = []
    for _, root, _ in MODELS:
        for c in cells(ROOT / root):
            att = [a for q in questions(c, keep) for a in q.get("attempts") or []]
            out.append(f"{sum(1 for a in att if _outcome(a) == 0)}/{len(att)}")
    return out


def episode_count(keep: Any) -> int:
    """Every attempt on the figure, for the accessible description."""
    return sum(
        len(q.get("attempts") or [])
        for _, root, _ in MODELS
        for c in cells(ROOT / root)
        for q in questions(c, keep)
    )


def write(svg: str | None, name: str) -> None:
    """Write one figure, refusing rather than emitting an empty one."""
    if svg is None:
        raise SystemExit(f"nothing to plot for {name}")
    (HERE / name).write_text(svg, encoding="utf-8")
    print(f"  wrote results-ontology/{name}")


def main() -> None:
    """Build the two outcome figures and the three per-attempt measurements."""
    # the rung names carry the deadline, which has to span every root on the
    # figure rather than being taken from one of them
    all_deadlines = [s for _, root, _ in MODELS for s in _deadlines(ROOT / root)]
    deadline = deadline_label(all_deadlines)
    states = outcome_labels(all_deadlines)

    #: The measurement figures cover the whole corpus. Splitting them the way the
    #: outcome pair is split would say nothing: what an attempt cost and how long
    #: it spent in the server does not depend on whether its record is a control.
    every = lambda qid: True  # noqa: E731
    n_all = len({q for _, per in rows_for(lambda *a: None, every) for q in per})
    banner = f"three models x {n_all} questions x three attempts."

    # --- outcome -----------------------------------------------------------
    def outcome_cell(a, qid, name, root, arm, i):
        rung = _outcome(a)
        stroke = (
            f' stroke="{MUTED}" stroke-width="1.4"' if rung == len(states) - 1 else ""
        )
        return (_OUTCOME_FILL[rung], stroke, f"{name} · {qid} · {states[rung]}")

    for name, keep, title in (
        (
            "outcome-by-model.svg",
            every,
            "Outcome per Attempt, by Model — Cross Graph Ontology Expansion",
        ),
        (
            "outcome-by-model-unprompted.svg",
            lambda qid: not is_control(qid),
            "Outcome per Attempt, by Model — Cross Graph Ontology Expansion, "
            "Unprompted Questions",
        ),
    ):
        rows = rows_for(outcome_cell, keep)
        n_q = len({q for _, per in rows for q in per})
        write(
            _grid(
                rows,
                legend=lambda x0: _swatch_legend(x0, states),
                totals=("exact", exact_totals(keep)),
                title=title,
                order=paired_order,
                desc=f"{episode_count(keep)} episodes: three models x {n_q} "
                "questions x three attempts.",
            ),
            name,
        )

    # --- server time -------------------------------------------------------
    get_time = lambda a, qid, root, arm, i: _server_s(a)  # noqa: E731
    times = every_value(get_time, every)
    lo, hi = _domain(times)
    mid = _median(times)
    shade = _heat(lo, hi, mid)

    def time_cell(a, qid, name, root, arm, i):
        seconds = _server_s(a)
        if seconds is None:
            return (
                SURFACE,
                f' stroke="{AXIS}" stroke-width="1.2"',
                f"{name} · {qid} · not measured",
            )
        attrs = f' stroke="{INK}" stroke-width="1.6"' if is_timeout(a) else ""
        return (shade(seconds), attrs, f"{name} · {qid} · {seconds:.1f}s")

    write(
        _grid(
            rows_for(time_cell, every),
            legend=_ramp_legend(
                lo,
                hi,
                mid,
                lambda v: f"{v:g}s",
                deadline,
                (RAMP[-3], f' stroke="{INK}" stroke-width="1.6"'),
            ),
            totals=("total", totals_for(get_time, lambda v: f"{v:.0f}s", every)),
            title="Server Time per Attempt, by Model — Cross Graph Ontology Expansion",
            order=paired_order,
            desc="Heatmap of seconds spent inside the server, " + banner,
        ),
        "server-time-by-model.svg",
    )

    # --- cost --------------------------------------------------------------
    get_cost = lambda a, qid, root, arm, i: cost_of(root, qid, arm, i)  # noqa: E731
    costs = every_value(get_cost, every)
    lo, hi = _domain(costs)
    mid_cost = _median(costs)
    shade_cost = _heat(lo, hi, mid_cost)

    def cost_cell(a, qid, name, root, arm, i):
        usd = cost_of(root, qid, arm, i)
        if usd is None:
            return (
                SURFACE,
                f' stroke="{AXIS}" stroke-width="1.2"',
                f"{name} · {qid} · {deadline}, no cost reported",
            )
        return (shade_cost(usd), "", f"{name} · {qid} · ${usd:.3f}")

    write(
        _grid(
            rows_for(cost_cell, every),
            legend=_ramp_legend(
                lo,
                hi,
                mid_cost,
                lambda v: f"${v:.2f}",
                f"{deadline} — no cost reported",
                (SURFACE, f' stroke="{AXIS}" stroke-width="1.2"'),
            ),
            totals=("total", totals_for(get_cost, lambda v: f"${v:.2f}", every)),
            title="Cost per Attempt, by Model — Cross Graph Ontology Expansion",
            order=paired_order,
            desc="Heatmap of US dollars per attempt, " + banner,
        ),
        "cost-by-model.svg",
    )

    # --- queries -----------------------------------------------------------
    get_ran = lambda a, qid, root, arm, i: _queries(a)  # noqa: E731
    ran = every_value(get_ran, every)
    lo, hi = _domain(ran)
    mid_ran = _median(ran)
    shade_ran = _heat(lo, hi, mid_ran)

    def query_cell(a, qid, name, root, arm, i):
        count = _queries(a)
        if count is None:
            return (
                SURFACE,
                f' stroke="{AXIS}" stroke-width="1.2"',
                f"{name} · {qid} · ran no queries",
            )
        attrs = f' stroke="{INK}" stroke-width="1.6"' if is_timeout(a) else ""
        word = "query" if count == 1 else "queries"
        return (shade_ran(count), attrs, f"{name} · {qid} · {count:.0f} {word}")

    write(
        _grid(
            rows_for(query_cell, every),
            legend=_ramp_legend(
                lo,
                hi,
                mid_ran,
                lambda v: f"{v:g}",
                deadline,
                (RAMP[-3], f' stroke="{INK}" stroke-width="1.6"'),
                unit=" queries",
            ),
            totals=("total", totals_for(get_ran, lambda v: f"{v:.0f}", every)),
            title="Queries per Attempt, by Model — Cross Graph Ontology Expansion",
            order=paired_order,
            desc="Heatmap of queries run per attempt, " + banner,
        ),
        "queries-by-model.svg",
    )

    # --- affordability curves ----------------------------------------------
    # The grids above put one square per attempt, which cannot show a sweep: a
    # budget is a continuous axis, not a condition. These are the other view, and
    # exact everywhere rather than sampled at the caps SUMMARY.md tabulates — a
    # table of four columns can hide a crossing between two of them, and where
    # the lines cross is the whole point. One per resource, because the two
    # budgets are different currencies and a model cheap in one can be dear in
    # the other.
    from okn_benchmark.budget import load as load_episodes

    eps = {root.split("-")[1]: load_episodes(ROOT / root) for _, root, _ in MODELS}
    for attr, stem, kind, xlab, xfmt in (
        (
            "cost",
            "budget-by-cost",
            "Token",
            "token budget per attempt (US dollars, log scale)",
            lambda v: f"${v:g}",
        ),
        (
            "server_s",
            "budget-by-server-time",
            "Server-Time",
            "server-time budget per attempt (seconds, log scale)",
            lambda v: f"{v:g}s",
        ),
    ):
        write(
            budget_curve_svg(
                [
                    (
                        name,
                        sorted(
                            getattr(e, attr)
                            for e in eps[root.split("-")[1]]
                            if e.ok and getattr(e, attr) is not None
                        ),
                    )
                    for name, root, _ in MODELS
                ],
                title=f"Answers Affordable at a Given {kind} Budget — {CORPUS_TITLE}",
                desc=f"Correct answers within a {kind.lower()} budget of x per "
                "attempt, three models, 36 attempts each.",
                x_label=xlab,
                x_fmt=xfmt,
            ),
            f"{stem}.svg",
        )


if __name__ == "__main__":
    main()
