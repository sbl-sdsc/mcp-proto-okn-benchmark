"""Re-read the cross-graph episodes under a resource budget.

    uv run python results-cross/build_budget.py

The study ran with no ceiling but the 900s agent timeout, so the ablations land
in SUMMARY.md as efficiency costs rather than accuracy ones. Under a budget they
are the same thing, and asking that question needs no new episodes: what each
attempt consumed is already recorded, so a budget can be applied to the finished
runs. An episode counts only if it was correct *and* stayed inside the budget.

This is the only one of the three corpora with an arm axis — the two ablations
are separate conditions — so it is the only one that can ask what withholding
something costs *in budget*, rather than only what each model spends.

Writes markdown to stdout, so the tables in SUMMARY.md can be regenerated rather
than only trusted. Nothing here re-runs an agent or touches an endpoint. See
:mod:`okn_benchmark.budget` for what the reading can and cannot establish.

Derived from a contribution by Andrew Su (PR #1), adapted to the reorganized
layout and to the shared, tested reader in the package.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from okn_benchmark.budget import (
    budget_for,
    check_complete,
    load,
    uncapped,
    within,
)

ROOT = Path(__file__).resolve().parent.parent
CORPUS = "cross"

MODELS = (("Opus 5", "opus"), ("Sonnet 5", "sonnet"), ("Haiku 4.5", "haiku"))

#: The three arms, equipped first because it is the baseline the other two are
#: measured against.
ARMS = (
    ("all tools · KG named", "named"),
    ("all tools · KG not named", "unnamed"),
    ("−6 tools · KG named", "ablated"),
)

SERVER_CAPS = (10.0, 20.0, 40.0, 80.0)
COST_CAPS = (0.25, 0.50, 1.00, 1.50)

#: Fraction of the equipped arm's uncapped score the inverted table asks every
#: arm to reach. Half is low enough that all nine arms can get there — at 3/4
#: the two weakest never do, and a table of "never" says less than a ratio does.
TARGET = 0.5


def arm_of(condition: str) -> str:
    """Which arm a condition belongs to, from its folder name alone."""
    if "no-6-tools" in condition:
        return "ablated"
    return "unnamed" if "kg-not-named" in condition else "named"


def load_arms(slug: str) -> dict[str, list]:
    """One runs root, split into its three arms."""
    root = ROOT / f"runs-{slug}-{CORPUS}"
    out: dict[str, list] = {}
    for _, arm in ARMS:
        eps = load(root, keep=lambda c, a=arm: arm_of(c) == a)
        check_complete(eps, f"runs-{slug}-{CORPUS}/{arm}")
        out[arm] = eps
    return out


def _table(runs, attr, caps, head) -> str:
    lines = [
        f"| Model | Condition | {' | '.join(head)} | no cap |",
        "|---|---|" + "---:|" * (len(caps) + 1),
    ]
    for name, slug in MODELS:
        for i, (arm_label, arm) in enumerate(ARMS):
            eps = runs[slug][arm]
            cells = [str(within(eps, attr, c)) for c in caps]
            cells.append(f"**{uncapped(eps)}**")
            model = f"**{name}**" if i == 0 else ""
            lines.append(f"| {model} | {arm_label} | {' | '.join(cells)} |")
    return "\n".join(lines)


def _inverted(runs) -> str:
    lines = [
        "| Model | Target | Condition | Server budget | vs equipped | "
        "Cost budget | vs equipped |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for name, slug in MODELS:
        base = uncapped(runs[slug]["named"])
        target = math.ceil(TARGET * base)
        ref_s = budget_for(runs[slug]["named"], "server_s", target)
        ref_c = budget_for(runs[slug]["named"], "cost", target)
        for i, (arm_label, arm) in enumerate(ARMS):
            eps = runs[slug][arm]
            s = budget_for(eps, "server_s", target)
            c = budget_for(eps, "cost", target)
            cells = [
                f"{s:.1f}s" if s else "never",
                f"{s / ref_s:.1f}×" if s and ref_s else "—",
                f"${c:.2f}" if c else "never",
                f"{c / ref_c:.1f}×" if c and ref_c else "—",
            ]
            model = f"**{name}**" if i == 0 else ""
            tgt = f"{target}/36" if i == 0 else ""
            lines.append(f"| {model} | {tgt} | {arm_label} | {' | '.join(cells)} |")
    return "\n".join(lines)


def main() -> None:
    """Print the three budget tables that section 9 of SUMMARY.md carries."""
    runs = {slug: load_arms(slug) for _, slug in MODELS}

    print("### Under a server-time budget\n")
    print(_table(runs, "server_s", SERVER_CAPS, [f"≤{c:.0f}s" for c in SERVER_CAPS]))
    print("\n### Under a token budget\n")
    print(_table(runs, "cost", COST_CAPS, [f"≤${c:.2f}" for c in COST_CAPS]))
    print(
        f"\n### Budget needed to reach {TARGET:.0%} of the equipped arm's "
        "uncapped score\n"
    )
    print(_inverted(runs))


if __name__ == "__main__":
    main()
