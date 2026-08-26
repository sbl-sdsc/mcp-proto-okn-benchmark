"""Re-read recorded episodes under a resource budget.

A study run with no ceiling but the agent timeout reports its costs as
*efficiency*: this arm spent more, that model was slower. Under a budget those
are the same thing as capability — an answer you could not afford is not an
answer — and asking the question needs no new episodes, because what each
attempt consumed is already recorded. So a budget can be applied to finished
runs: an episode counts only if it was correct **and** stayed inside the cap.

The honest limit, which every caller must state: this is **censoring, not a run
under a constraint**. An agent *told* it had twenty seconds of endpoint time
would triage rather than be truncated, so it should score better than this
predicts. Capped counts are therefore a floor on the capped arm's score, and
gaps between arms a ceiling on the effect. What this establishes is that the
effect exists and which resource it is denominated in — not its size.

One thing it does NOT have to qualify. It reads the resource use of *correct*
episodes only, and an episode killed at the timeout produced no answer, so it is
a failure at every budget and never enters a numerator. The ``>=`` that marks a
lower bound in the summary totals has no counterpart here — enforced by
:func:`check_complete`, which raises rather than quietly reporting a hole as a
number.
"""

from __future__ import annotations

import csv
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


class BudgetDataError(RuntimeError):
    """A recorded run cannot support a budget reading."""


@dataclass(frozen=True)
class Episode:
    """One attempt: whether it was right, and what it spent getting there."""

    question: str
    condition: str
    attempt: int
    ok: bool
    server_s: float
    #: ``None`` when the agent host never exited cleanly, so the price was never
    #: reported. Not zero — zero is a claim about spending, ``None`` is the
    #: absence of one, and the difference decides whether a cost budget can be
    #: applied to this episode at all.
    cost: float | None


def _cost_of(root: Path, question: str, condition: str, attempt: int) -> float | None:
    """What one attempt cost, read back from its ``agent.json``.

    ``summary.csv`` does not carry cost, so it comes from the per-attempt record
    the agent host wrote. The same lookup appears in every
    ``results-*/build_comparison.py``; it lives here so a budget reading and a
    cost figure can never disagree about what an episode cost.
    """
    path = (
        root / f"{question}_results" / condition / f"attempt-{attempt}" / "agent.json"
    )
    try:
        value = json.loads(path.read_text(encoding="utf-8")).get("total_cost_usd")
    except (OSError, ValueError):
        return None
    return float(value) if isinstance(value, int | float) and value > 0 else None


def load(root: Path, *, keep: Callable[[str], bool] | None = None) -> list[Episode]:
    """Every episode of one runs root.

    ``keep`` filters on the condition name, for a corpus whose arms are separate
    conditions. A single-condition corpus passes nothing and gets all of them.
    """
    out: list[Episode] = []
    with (root / "summary.csv").open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            condition = row["condition"]
            if keep is not None and not keep(condition):
                continue
            attempt = int(row["attempt"])
            out.append(
                Episode(
                    question=row["question"],
                    condition=condition,
                    attempt=attempt,
                    # `ordered` rather than `exact`: a budget reading counts an
                    # episode a reader would accept, and a right-rows-wrong-order
                    # answer is not one.
                    ok=row["ordered"].strip().lower() in ("true", "1"),
                    server_s=float(row["server_s"]),
                    cost=_cost_of(root, row["question"], condition, attempt),
                )
            )
    return out


def check_complete(episodes: list[Episode], label: str) -> None:
    """Refuse to report if any correct episode has an incomplete record.

    The whole claim that these counts are not lower bounds rests on this. A
    silent hole would look exactly like a real result — an episode with no
    recorded cost simply never counts, which is indistinguishable from one that
    was too expensive.
    """
    missing = [e for e in episodes if e.ok and e.cost is None]
    if missing:
        first = missing[0]
        raise BudgetDataError(
            f"{label}: {len(missing)} correct episode(s) have no recorded cost, "
            f"so a cost budget cannot be applied to them "
            f"(first: {first.question} attempt {first.attempt})"
        )


def within(episodes: list[Episode], attr: str, cap: float) -> int:
    """Episodes that were correct *and* stayed inside ``cap``.

    An episode with no recorded value for ``attr`` never counts. That is the
    conservative direction: it cannot be shown to have fitted the budget.
    """
    n = 0
    for e in episodes:
        if not e.ok:
            continue
        spent = getattr(e, attr)
        if spent is not None and spent <= cap:
            n += 1
    return n


def uncapped(episodes: list[Episode]) -> int:
    """Correct episodes at any budget — the column every cap is read against."""
    return sum(1 for e in episodes if e.ok)


def budget_for(episodes: list[Episode], attr: str, target: int) -> float | None:
    """The smallest budget at which ``target`` episodes still count.

    That is the ``target``-th cheapest correct episode: anything less excludes
    it. ``None`` when the set never reaches the target at any budget, which is a
    different statement from "needs a large one" and must not be rendered as a
    number.
    """
    spent = sorted(
        getattr(e, attr) for e in episodes if e.ok and getattr(e, attr) is not None
    )
    return spent[target - 1] if len(spent) >= target else None
