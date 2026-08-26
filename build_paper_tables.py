"""Emit the manuscript's tables from the recorded episodes.

    uv run python build_paper_tables.py

The manuscript quotes numbers that also appear in ``results-*/SUMMARY.md``. Typing
them twice is how a paper ends up disagreeing with its own repository, so they are
generated here from the same episodes both read, and pasted rather than retyped.

Nothing here runs a model, touches an endpoint, or needs the network: every number
comes from ``runs-*/conditions/*.json`` and the ``agent.json`` each attempt left
behind.

Exactness is ``ordered_exact`` — right rows *and* right order — throughout.
That is the stricter of the two criteria, the one the figures' totals count, and
the one the manuscript already names as its headline measure. The
order-insensitive ``exact`` is higher for two arms and would quietly disagree
with Figure 2.

No cell is emphasised: the manuscript sets tables in plain text, so a bold
"total" column here would have to be stripped again on the way in.

See :mod:`okn_benchmark.budget` for what the budget reading in Table 4 can and
cannot establish.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "results-cross"))

from build_budget import ARMS, arm_of  # noqa: E402

from okn_benchmark.budget import load, uncapped, within  # noqa: E402

#: The three models, in the capability order every table in the study uses.
MODELS = (("Opus 5", "opus"), ("Sonnet 5", "sonnet"), ("Haiku 4.5", "haiku"))

#: The three studies, in the order the manuscript introduces them: the baseline
#: first, because it is the control the other two lean on.
STUDIES = (
    ("Single-graph baseline", "single"),
    ("Cross-graph integration", "cross"),
    ("Ontology expansion", "ontology"),
)

#: Budgets to tabulate. Two currencies, because a model cheap in one can be dear
#: in the other — which is the point Table 4 exists to make.
SERVER_CAPS = (10.0, 20.0, 40.0)
COST_CAPS = (0.10, 0.25, 0.50)


def attempts(slug: str, corpus: str, arm: str | None = None) -> list[dict]:
    """Every recorded attempt for one model and corpus, optionally one arm."""
    out = []
    for f in sorted((ROOT / f"runs-{slug}-{corpus}").glob("conditions/*.json")):
        if arm is not None and arm_of(f.name) != arm:
            continue
        for q in json.loads(f.read_text(encoding="utf-8"))["questions"]:
            out += [dict(a, _id=q["id"]) for a in q["attempts"]]
    return out


def n_exact(rows: list[dict]) -> int:
    """Attempts with the right rows in the right order."""
    return sum(bool(a.get("ordered_exact")) for a in rows)


def stalls(rows: list[dict]) -> int:
    """Attempts killed at the agent deadline having submitted nothing."""
    return sum(str(a.get("error") or "").startswith("agent timed out") for a in rows)


def spend(slug: str, corpus: str) -> tuple[float, int, float]:
    """Server seconds, queries run, and US dollars for one model and corpus."""
    rows = attempts(slug, corpus)
    server = sum((a.get("timing") or {}).get("server_s") or 0.0 for a in rows)
    queries = sum((a.get("metrics") or {}).get("queries_run") or 0 for a in rows)
    cost = 0.0
    for aj in (ROOT / f"runs-{slug}-{corpus}").glob("*_results/*/attempt-*/agent.json"):
        cost += json.loads(aj.read_text(encoding="utf-8")).get("total_cost_usd") or 0.0
    return server, queries, cost


def table_1() -> str:
    """Study design: what each corpus asks and how much of it there is."""
    rows = [
        "| Study | Records | Conditions | Episodes | Question asked |",
        "|---|---:|---:|---:|---|",
    ]
    asks = {
        "single": "Can a model query one knowledge graph correctly?",
        "cross": "What is the server's tooling worth?",
        "ontology": "Does a model walk an ontology hierarchy unprompted?",
    }
    # No total row: the episode count is stated in the surrounding prose, and a
    # row of three blank cells reads as missing data rather than as a sum.
    for i, (name, corpus) in enumerate(STUDIES, 1):
        records = len(list((ROOT / f"benchmarks-{corpus}").glob("*.rq")))
        conds = len(list((ROOT / f"runs-opus-{corpus}").glob("conditions/*.json")))
        eps = sum(len(attempts(slug, corpus)) for _, slug in MODELS)
        rows.append(f"| {i}. {name} | {records} | {conds} | {eps} | {asks[corpus]} |")
    return "\n".join(rows)


def table_2() -> str:
    """The headline: exact attempts by model and study, one grid."""
    rows = [
        "| | " + " | ".join(n for n, _ in MODELS) + " |",
        "|---|" + "---:|" * len(MODELS),
    ]

    def line(label: str, counts: list[int], of: int) -> str:
        return f"| {label} (of {of}) | " + " | ".join(str(c) for c in counts) + " |"

    rows.append(
        line(
            "Single-graph baseline",
            [n_exact(attempts(s, "single")) for _, s in MODELS],
            36,
        )
    )
    for _label, arm in ARMS:
        # Row labels are self-contained rather than indented continuations:
        # leading whitespace does not survive conversion to RTF, and an em-dash
        # marker is not wanted in the manuscript.
        pretty = {
            "named": "Cross-graph, all tools, KG named",
            "unnamed": "Cross-graph, KG not named",
            "ablated": "Cross-graph, six tools withheld",
        }[arm]
        rows.append(
            line(pretty, [n_exact(attempts(s, "cross", arm)) for _, s in MODELS], 36)
        )
    for arm, pretty in (
        ("-expand", "Ontology, question arm"),
        ("-exact", "Ontology, control arm (told not to expand)"),
    ):
        counts = [
            n_exact([a for a in attempts(s, "ontology") if arm in a["_id"]])
            for _, s in MODELS
        ]
        rows.append(line(pretty, counts, 18))
    return "\n".join(rows)


def table_3() -> str:
    """Efficiency and cost, per model per study."""
    rows = [
        "| Study | Model | Server time | Queries | Cost | Stalls |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for name, corpus in STUDIES:
        for i, (label, slug) in enumerate(MODELS):
            server, queries, cost = spend(slug, corpus)
            killed = stalls(attempts(slug, corpus))
            ge = "≥" if killed else ""
            study = name if i == 0 else ""
            rows.append(
                f"| {study} | {label} | {ge}{server:,.0f} s | {queries:,} | "
                f"{ge}${cost:,.2f} | {killed} |"
            )
    return "\n".join(rows)


def table_4() -> str:
    """Answers still affordable once a resource is rationed."""
    head = [f"≤{c:.0f} s" for c in SERVER_CAPS] + [f"≤${c:.2f}" for c in COST_CAPS]
    rows = [
        "| Study | Model | " + " | ".join(head) + " | no cap |",
        "|---|---|" + "---:|" * (len(head) + 1),
    ]
    for name, corpus in STUDIES:
        for i, (label, slug) in enumerate(MODELS):
            # The cross study has three arms; its equipped arm is the one the
            # other two studies are comparable with, so that is what is shown.
            eps = load(
                ROOT / f"runs-{slug}-{corpus}",
                keep=(lambda c: arm_of(c) == "named") if corpus == "cross" else None,
            )
            cells = [str(within(eps, "server_s", c)) for c in SERVER_CAPS]
            cells += [str(within(eps, "cost", c)) for c in COST_CAPS]
            cells.append(str(uncapped(eps)))
            study = name if i == 0 else ""
            rows.append(f"| {study} | {label} | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def main() -> None:
    """Print every manuscript table, ready to paste."""
    for n, caption, build in (
        (1, "Study design.", table_1),
        (2, "Exact attempts by model and study.", table_2),
        (3, "Endpoint time, queries and cost by model and study.", table_3),
        (4, "Answers still affordable under a resource budget.", table_4),
    ):
        print(f"### Table {n}. {caption}\n")
        print(build())
        print()


if __name__ == "__main__":
    main()
