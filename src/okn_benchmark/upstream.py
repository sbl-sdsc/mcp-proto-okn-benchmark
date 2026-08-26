"""Connect to the MCP server under test, over stdio or streamable HTTP.

This is the only place that knows whether a server is local or remote. Every
other layer sees the same :class:`Upstream`, which is what makes
``--profile mcp-okn.local.toml`` and ``--profile mcp-okn.remote.toml``
interchangeable.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client
from mcp.types import Tool

from .profiles import Profile


class UpstreamError(RuntimeError):
    """The server under test could not be reached."""


@dataclass
class Upstream:
    """A live session with the server under test."""

    session: ClientSession
    #: Every tool the server presents, as it presents them.
    tools: list[Tool]
    #: The server's MCP ``instructions`` block, or ``""``. Whether the agent
    #: ever sees this is the ablation's business, not ours — we only carry it.
    instructions: str
    #: ``serverInfo`` as reported. Note its ``version`` is the MCP SDK's, not
    #: the server's own build, so it is never a build signal.
    server_info: dict[str, Any]
    #: How long one forwarded call may wait for its reply, in seconds, or
    #: ``None`` to wait forever.
    #:
    #: Forever is the MCP client's default, and it is the wrong default here. A
    #: server that accepts ``tools/call`` and then loses the response leaves the
    #: session blocked with no way out: the agent cannot make another call, so
    #: the episode burns the rest of its budget in silence and is recorded as an
    #: agent timeout. Observed against the remote server as a 900s episode whose
    #: call log stops mid-run after 35s of server time -- the other 865s spent
    #: waiting on a reply that was never coming.
    #:
    #: Bounding it converts that into an ordinary failed tool call: the wait
    #: raises, :mod:`okn_benchmark.proxy` logs it like any other upstream error,
    #: and the agent gets an error string it can act on. A slow-but-alive server
    #: is still measured -- the bound is per call, and lands in ``server_time_s``
    #: like any other.
    call_timeout_s: float | None = None
    #: Why this session is no longer usable, once it stops being usable.
    #:
    #: A remote session can die mid-episode — the 429 that rate-limits
    #: ``get_descendants`` has been observed taking the whole streamable-HTTP
    #: session down with it. The connection cannot be used again, but the
    #: episode is not over: ``submit_csv`` is served locally and needs no
    #: upstream at all, so an agent that already has its answer can still hand
    #: it in. Recording the reason here, rather than letting the exception end
    #: the process, is what keeps that channel open — see
    #: :func:`okn_benchmark.proxy_main.serve_forwarding`.
    lost: str | None = None

    async def call(self, name: str, arguments: dict[str, Any]) -> types.CallToolResult:
        """Invoke one upstream tool and return its result unmodified.

        Raises :class:`UpstreamError` once the session has been lost, so the
        proxy reports it to the agent as an ordinary failed call.
        """
        if self.lost is not None:
            raise UpstreamError(self.lost)
        return await self.session.call_tool(
            name,
            arguments,
            read_timeout_seconds=(
                None
                if self.call_timeout_s is None
                else timedelta(seconds=self.call_timeout_s)
            ),
        )


@asynccontextmanager
async def connect(
    profile: Profile, *, call_timeout_s: float | None = None
) -> AsyncIterator[Upstream]:
    """Open a session with the server described by ``profile``.

    ``call_timeout_s`` bounds each forwarded tool call; see
    :attr:`Upstream.call_timeout_s` for why leaving it unbounded costs a whole
    episode when a reply goes missing.
    """
    if profile.transport == "stdio":
        params = StdioServerParameters(
            command=profile.command or "",
            args=list(profile.args),
            env={**os.environ, **(profile.env or {})},
            cwd=profile.cwd,
        )
        try:
            async with (
                stdio_client(params) as (read, write),
                ClientSession(read, write) as session,
            ):
                yield await _initialize(session, call_timeout_s)
        except UpstreamError:
            raise
        except Exception as exc:
            raise UpstreamError(f"could not start {profile.describe()}: {exc}") from exc
    else:
        try:
            async with (
                streamablehttp_client(profile.url or "", headers=profile.headers) as (
                    read,
                    write,
                    _,
                ),
                ClientSession(read, write) as session,
            ):
                yield await _initialize(session, call_timeout_s)
        except UpstreamError:
            raise
        except Exception as exc:
            raise UpstreamError(f"could not reach {profile.describe()}: {exc}") from exc


async def _initialize(
    session: ClientSession, call_timeout_s: float | None = None
) -> Upstream:
    result = await session.initialize()
    listed = await session.list_tools()
    info = result.serverInfo
    return Upstream(
        session=session,
        tools=list(listed.tools),
        instructions=result.instructions or "",
        server_info={"name": info.name, "version": info.version} if info else {},
        call_timeout_s=call_timeout_s,
    )
