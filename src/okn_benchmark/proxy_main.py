"""Entry point for the proxy subprocess that the agent connects to.

Claude Code spawns this via ``--mcp-config``. It connects upstream to the server
under test (when the level needs one), serves the filtered tool set over stdio,
and on shutdown writes the call log and whatever CSV was submitted to the paths
the parent gave it.

Run as ``python -m okn_benchmark.proxy_main`` — never invoked by a human.
"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from . import profiles
from .proxy import LEVELS, SUBMIT_TOOL, CallLog, Level, build_server, serve_stdio
from .upstream import Upstream, UpstreamError, connect


async def serve_forwarding(
    args: argparse.Namespace, level: Level, log: CallLog, disabled: frozenset[str]
) -> None:
    """Serve the full toolkit, and outlive the upstream session if it dies.

    A remote session can die mid-episode: the 429 that rate-limits
    ``get_descendants`` has been seen taking the whole streamable-HTTP session
    down with it, seconds after the tool call itself returned. Letting that
    exception end the process is the expensive mistake. ``submit_csv`` is served
    locally and needs no upstream at all, so an agent holding a finished answer
    could still hand it in — but the agent host does not report a vanished MCP
    server, it simply stops, and the episode burns its remaining budget in
    silence before being filed as an agent timeout. Four of ten attempts in the
    first ontology sweep ended that way.

    So the connection is held in its own task and the stdio server runs beside
    it. Losing the connection marks the session (:attr:`Upstream.lost`) and is
    recorded in the log; every forwarded call from then on fails with the reason
    the agent can read, and the answer channel stays open. Failing to *establish*
    it is still fatal, and still reported as a startup error — an episode that
    never had tools is a different thing from one that lost them.
    """
    profile = profiles.load(args.profile)
    ready: asyncio.Future[Upstream] = asyncio.get_running_loop().create_future()
    finished = asyncio.Event()

    async def hold() -> None:
        try:
            # The same bound the neutral tool gets, applied to every forwarded
            # call. Unbounded is the MCP default and it costs a whole episode
            # when a reply goes missing -- see Upstream.call_timeout_s.
            async with connect(profile, call_timeout_s=args.timeout) as upstream:
                ready.set_result(upstream)
                await finished.wait()
        except Exception as exc:
            reason = f"{type(exc).__name__}: {exc}".strip()[:500]
            if not ready.done():
                ready.set_exception(UpstreamError(reason))
            else:
                ready.result().lost = reason
                log.lose(reason)

    holder = asyncio.create_task(hold())
    try:
        upstream = await ready
    except BaseException:
        finished.set()
        await asyncio.gather(holder, return_exceptions=True)
        raise

    try:
        await serve_stdio(
            build_server(
                level,
                log,
                upstream=upstream,
                timeout=args.timeout,
                disabled=disabled,
                # An ablation's premise is that the withheld tool's
                # capability is gone, so the guard follows from the
                # withholding rather than needing its own flag.
                guard=bool(disabled),
                exempt=frozenset(args.leak_exempt or ()),
                strict_upstream_errors=args.strict_upstream_errors,
            )
        )
    finally:
        finished.set()
        await asyncio.gather(holder, return_exceptions=True)


async def _main(args: argparse.Namespace) -> None:
    level: Level = LEVELS[args.level]
    disabled = frozenset(args.without_tool or ())
    # Eager persistence: the agent host kills this process rather than
    # closing the stream, so anything written only at shutdown is lost.
    log = CallLog(log_path=Path(args.log), csv_path=Path(args.csv))
    log.flush()

    try:
        if level == "A":
            # The floor is server-independent by definition: nothing upstream.
            await serve_stdio(build_server(level, log, timeout=args.timeout))
        else:
            await serve_forwarding(args, level, log, disabled)
    except Exception as exc:
        # Dying here means the agent host registers no tools and the agent
        # reports it cannot do the task — which is indistinguishable from a
        # wrong answer unless the reason is written down. Our stderr goes to
        # the host, which discards it, so the log is the only channel out.
        log.fail(f"{type(exc).__name__}: {exc}".strip()[:500])
        raise
    finally:
        # Belt-and-braces; every mutation already flushed.
        log.flush()


def main() -> None:
    """Parse arguments and serve."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--level", choices=list(LEVELS), required=True)
    ap.add_argument("--profile", help="server profile TOML; required for all-tools")
    ap.add_argument("--log", required=True, help="where to write the call log")
    ap.add_argument("--csv", required=True, help="where to write the submitted CSV")
    ap.add_argument(
        "--timeout",
        type=float,
        default=120.0,
        help=(
            "seconds one tool call may take: the SPARQL floor's HTTP timeout, "
            "and the read timeout on every forwarded call"
        ),
    )
    ap.add_argument(
        "--strict-upstream-errors",
        action="store_true",
        help=(
            "mark a reply that carries an upstream error in its payload as a "
            "failed call, so the agent sees an error rather than an empty "
            "result. Off by default: it changes what the agent experiences, "
            "and a server that fails softly is a finding about that server."
        ),
    )
    ap.add_argument(
        "--without-tool",
        action="append",
        metavar="NAME",
        help="withhold this tool from the agent. Repeatable.",
    )
    ap.add_argument(
        "--leak-exempt",
        action="append",
        metavar="NAME",
        help="let this tool introduce graph shortnames anyway. Repeatable.",
    )
    args = ap.parse_args()

    if LEVELS[args.level] == "C" and not args.profile:
        ap.error("--level all-tools needs --profile")
    if args.without_tool and LEVELS[args.level] == "A":
        ap.error("--without-tool applies to --level all-tools; sparql-only is fixed")
    if SUBMIT_TOOL in (args.without_tool or ()):
        ap.error(
            f"--without-tool cannot withhold {SUBMIT_TOOL}: it is the answer channel"
        )

    asyncio.run(_main(args))


if __name__ == "__main__":
    main()
