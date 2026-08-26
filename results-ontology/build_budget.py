"""Re-read the ontology episodes under a resource budget.

    uv run python results-ontology/build_budget.py

The study reports what each model spent as an efficiency figure. Under a budget
that is capability instead — an answer you could not afford is not an answer —
and the question needs no new episodes, because what every attempt consumed is
already recorded. An episode counts only if it was correct *and* stayed inside
the cap.

This corpus has ONE condition, so unlike the cross-graph study there is no arm
to compare against: the table is model against budget.

It is by far the most endpoint-expensive of the three corpora — the same twelve
records cost roughly six times the single-graph study's server time, because
walking a closure is what strains the endpoint — so a server budget bites here
harder than anywhere else.

Writes markdown to stdout, so the tables in SUMMARY.md can be regenerated rather
than only trusted. Nothing here re-runs an agent or touches an endpoint. See
:mod:`okn_benchmark.budget` for what the reading can and cannot establish.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from okn_benchmark.budget import (
    check_complete,
    load,
    uncapped,
    within,
)

ROOT = Path(__file__).resolve().parent.parent
CORPUS = "ontology"

#: The three runs, in capability order — the order every table in SUMMARY.md
#: uses, so a reader meets them the same way each time.
MODELS = (("Opus 5", "opus"), ("Sonnet 5", "sonnet"), ("Haiku 4.5", "haiku"))

#: Budgets to tabulate. Chosen to bracket the median attempt rather than to
#: flatter a conclusion: showing a range is the point, because no single budget
#: is privileged and a reader who wants a different one can see the shape of the
#: curve on either side of it.
SERVER_CAPS = (10.0, 20.0, 40.0, 80.0)
COST_CAPS = (0.05, 0.10, 0.25, 0.50)


def _table(runs, attr, caps, head) -> str:
    lines = [
        f"| Model | {' | '.join(head)} | no cap |",
        "|---|" + "---:|" * (len(caps) + 1),
    ]
    for name, slug in MODELS:
        eps = runs[slug]
        cells = [str(within(eps, attr, c)) for c in caps]
        cells.append(f"**{uncapped(eps)}**")
        lines.append(f"| {name} | {' | '.join(cells)} |")
    return "\n".join(lines)


def main() -> None:
    """Print the two budget tables that section 7 of SUMMARY.md carries."""
    runs = {}
    for _, slug in MODELS:
        eps = load(ROOT / f"runs-{slug}-{CORPUS}")
        check_complete(eps, f"runs-{slug}-{CORPUS}")
        runs[slug] = eps

    print("### Under a server-time budget\n")
    print(_table(runs, "server_s", SERVER_CAPS, [f"≤{c:.0f}s" for c in SERVER_CAPS]))
    print("\n### Under a token budget\n")
    print(_table(runs, "cost", COST_CAPS, [f"≤${c:.2f}" for c in COST_CAPS]))
    print("\nEpisodes answered correctly and within the budget, out of 36.")


if __name__ == "__main__":
    main()
