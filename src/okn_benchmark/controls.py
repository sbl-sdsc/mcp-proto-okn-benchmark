"""Known wrong answers, executed once and reused for diagnosis.

A score tells you an answer missed. It does not tell you WHICH mistake produced
it, and for a corpus built around specific traps that is the more useful fact. A
*control* is the answer key with exactly one thing broken — the hierarchy walk
replaced by the bare term, the join moved onto a gene symbol — so an answer that
reproduces a control's table is not merely wrong, it is wrong in a named,
anticipated way.

This module finds those queries, runs them against the same endpoint the answer
keys use, and hands :func:`okn_benchmark.score.compare` a name -> rows mapping.
Scoring is untouched by the result; a control hit changes what a miss is CALLED,
never what it scores.

Layout. Controls live outside the corpus directory, because they are NOT records
and a corpus directory should hold nothing that a naive ``*.rq`` sweep would
mistake for one::

    controls-ontology/<tier>/<Name>.rq

The tier folder is how a control reaches its records: every record whose id ends
``_<tier>`` is diagnosed against every control in that folder. That keeps the
association implicit and unconfigurable — there is no manifest to fall out of
step with the filesystem.

Caching mirrors :mod:`okn_benchmark.reference`: keyed on the query text, so a
control that is edited is re-run and one that is not is never re-run. Controls
are plain SPARQL with no ``#+`` header — they are not records and carry no prose.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

from .endpoint import ENGINE, FEDERATION_ENDPOINT, SparqlError, run_sparql
from .rqfile import tier_of
from .score import Row

#: Where cached control tables live. Beside the reference cache and for the same
#: reason: a relative path produced a different cache per working directory.
CACHE_ROOT = Path.home() / ".cache" / "okn-benchmark" / "controls"


@dataclass
class ControlResult:
    """One control query, run."""

    #: ``<tier>/<Name>`` — the tier folder plus the file stem. Unique, and it
    #: reads as a diagnosis on its own ("hormonesecretion/C-symbol-join").
    name: str
    tier: str
    rows: list[Row]
    #: sha of the query text. A control whose SPARQL changed must be re-run;
    #: one that did not must not be, or every scoring pass hits the endpoint.
    digest: str
    ok: bool = True
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        """Render for JSON."""
        return {
            "name": self.name,
            "tier": self.tier,
            "rows": self.rows,
            "digest": self.digest,
            "ok": self.ok,
            "error": self.error,
        }


@dataclass
class ControlSet:
    """Every control for one directory, grouped by the tier it diagnoses."""

    root: str
    endpoint: str
    engine: str = ENGINE
    results: dict[str, ControlResult] = field(default_factory=dict)

    def for_tier(self, tier: str | None) -> dict[str, list[Row]]:
        """The name -> rows mapping to hand :func:`score.compare`.

        Only controls that ran cleanly are offered. A control that errored would
        otherwise contribute an empty table, and an agent that submitted nothing
        would then "match" it — a false diagnosis, which is worse than none.
        """
        if tier is None:
            return {}
        return {
            r.name: r.rows
            for r in self.results.values()
            if r.tier == tier and r.ok and r.rows
        }

    def for_record(self, record_id: str) -> dict[str, list[Row]]:
        """The controls that diagnose this record, found via its tier."""
        return self.for_tier(tier_of(record_id))

    def as_dict(self) -> dict[str, Any]:
        """Render for JSON."""
        return {
            "root": self.root,
            "endpoint": self.endpoint,
            "engine": self.engine,
            "results": {k: v.as_dict() for k, v in self.results.items()},
        }


def discover(root: Path) -> list[tuple[str, str, Path]]:
    """Every control under ``root``, as ``(name, tier, path)``.

    Sorted so the mapping handed to the classifier has a stable order, which
    decides the label when two controls happen to produce identical tables.
    """
    out: list[tuple[str, str, Path]] = []
    for p in sorted(root.glob("*/*.rq")):
        out.append((f"{p.parent.name}/{p.stem}", p.parent.name, p))
    return out


def cache_path(root: Path, cache_root: Path = CACHE_ROOT) -> Path:
    """Where a control directory's tables are cached."""
    key = hashlib.sha256(str(root.resolve()).encode("utf-8")).hexdigest()[:16]
    return cache_root / f"{root.name}-{key}.json"


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def load(path: Path) -> ControlSet | None:
    """Read a cached control set, or ``None`` if it isn't there."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    cs = ControlSet(
        root=raw.get("root", ""),
        endpoint=raw.get("endpoint", ""),
        engine=raw.get("engine", ENGINE),
    )
    for k, v in (raw.get("results") or {}).items():
        cs.results[k] = ControlResult(
            name=v["name"],
            tier=v["tier"],
            rows=v.get("rows") or [],
            digest=v.get("digest", ""),
            ok=bool(v.get("ok", True)),
            error=v.get("error"),
        )
    return cs


def save(cs: ControlSet, path: Path) -> Path:
    """Write a control set to the cache."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cs.as_dict(), indent=2), encoding="utf-8")
    return path


async def build(
    root: Path,
    *,
    timeout: float = 120.0,
    cached: ControlSet | None = None,
) -> ControlSet:
    """Run every control under ``root``, reusing unchanged cached tables.

    A control that fails is recorded rather than raised: one broken diagnostic
    should not stop a scoring run, it should just stop being offered as an
    explanation.
    """
    cs = ControlSet(root=str(root.resolve()), endpoint=FEDERATION_ENDPOINT)
    todo = discover(root)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        for name, tier, path in todo:
            text = path.read_text(encoding="utf-8")
            dg = _digest(text)
            prev = cached.results.get(name) if cached else None
            if prev is not None and prev.digest == dg and prev.ok:
                cs.results[name] = prev
                continue
            try:
                out = await run_sparql(text, timeout=timeout, client=client)
            except SparqlError as exc:
                cs.results[name] = ControlResult(
                    name,
                    tier,
                    [],
                    dg,
                    ok=False,
                    error=str(exc).splitlines()[0][:300],
                )
                continue
            cs.results[name] = ControlResult(name, tier, out["rows"], dg, ok=True)
    return cs
