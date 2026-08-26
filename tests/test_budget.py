"""The budget reading, and the guard the whole claim rests on."""

from __future__ import annotations

import json

import pytest

from okn_benchmark.budget import (
    BudgetDataError,
    Episode,
    budget_for,
    check_complete,
    load,
    uncapped,
    within,
)


def ep(ok=True, server_s=1.0, cost=0.10, question="q", attempt=1):
    return Episode(
        question=question,
        condition="c",
        attempt=attempt,
        ok=ok,
        server_s=server_s,
        cost=cost,
    )


# --- the guard --------------------------------------------------------------
# A correct episode with no recorded cost simply never counts, which is
# indistinguishable from one that was too expensive. That is why it raises.


def test_guard_fires_when_a_correct_episode_has_no_cost():
    with pytest.raises(BudgetDataError, match="no recorded cost"):
        check_complete([ep(), ep(cost=None)], "runs-x")


def test_guard_names_the_first_offender_so_it_can_be_found():
    with pytest.raises(BudgetDataError, match="bad-q attempt 3"):
        check_complete([ep(cost=None, question="bad-q", attempt=3)], "runs-x")


def test_an_incorrect_episode_without_a_cost_is_not_an_error():
    """A failed episode never enters a numerator, so its price is irrelevant."""
    check_complete([ep(ok=False, cost=None)], "runs-x")


# --- counting ---------------------------------------------------------------


def test_within_excludes_incorrect_episodes_however_cheap():
    eps = [ep(ok=False, server_s=0.1), ep(ok=True, server_s=0.1)]
    assert within(eps, "server_s", 10.0) == 1


def test_within_is_inclusive_of_the_cap():
    assert within([ep(server_s=20.0)], "server_s", 20.0) == 1


def test_within_excludes_an_episode_with_no_recorded_value():
    """Conservative direction: it cannot be shown to have fitted the budget."""
    assert within([ep(cost=None)], "cost", 999.0) == 0


def test_uncapped_counts_every_correct_episode():
    assert uncapped([ep(), ep(ok=False), ep()]) == 2


# --- the inverted reading ---------------------------------------------------


def test_budget_for_is_the_nth_cheapest_correct_episode():
    eps = [ep(server_s=5.0), ep(server_s=1.0), ep(server_s=3.0)]
    assert budget_for(eps, "server_s", 2) == 3.0


def test_budget_for_returns_none_rather_than_a_number_when_unreachable():
    """ "Never" and "needs a large budget" are different claims."""
    assert budget_for([ep(), ep(ok=False)], "server_s", 2) is None


# --- loading ----------------------------------------------------------------


HEADER = (
    "question,tier,condition,server,tools,kg_hint,attempt,attempts_total,blocked,"
    "exact,ordered,f1,queries,tools_called,wall_s,server_s,notes\n"
)


def _root(tmp_path, rows, costs):
    (tmp_path / "summary.csv").write_text(HEADER + rows, encoding="utf-8")
    for (q, cond, n), cost in costs.items():
        d = tmp_path / f"{q}_results" / cond / f"attempt-{n}"
        d.mkdir(parents=True)
        if cost is not None:
            (d / "agent.json").write_text(json.dumps({"total_cost_usd": cost}))
    return tmp_path


def test_load_reads_cost_from_the_attempt_not_the_summary(tmp_path):
    root = _root(
        tmp_path,
        "q1,t,cond-a,s,all,tags,1,3,false,true,true,1.0,2,,10.0,4.5,\n",
        {("q1", "cond-a", 1): 0.42},
    )
    (e,) = load(root)
    assert (e.ok, e.server_s, e.cost) == (True, 4.5, 0.42)


def test_load_reports_a_missing_agent_json_as_none_not_zero(tmp_path):
    root = _root(
        tmp_path,
        "q1,t,cond-a,s,all,tags,1,3,false,true,true,1.0,2,,10.0,4.5,\n",
        {("q1", "cond-a", 1): None},
    )
    assert load(root)[0].cost is None


def test_load_scores_on_ordered_not_exact(tmp_path):
    """Right rows in the wrong order is not an answer a reader would accept."""
    root = _root(
        tmp_path,
        "q1,t,cond-a,s,all,tags,1,3,false,true,false,0.9,2,,10.0,4.5,\n",
        {("q1", "cond-a", 1): 0.1},
    )
    assert load(root)[0].ok is False


def test_keep_filters_by_condition_for_a_multi_arm_corpus(tmp_path):
    rows = (
        "q1,t,cond-a,s,all,tags,1,3,false,true,true,1.0,2,,10.0,1.0,\n"
        "q1,t,cond-b,s,all,none,1,3,false,true,true,1.0,2,,10.0,2.0,\n"
    )
    root = _root(tmp_path, rows, {("q1", "cond-a", 1): 0.1, ("q1", "cond-b", 1): 0.1})
    kept = load(root, keep=lambda c: c == "cond-b")
    assert [e.server_s for e in kept] == [2.0]
