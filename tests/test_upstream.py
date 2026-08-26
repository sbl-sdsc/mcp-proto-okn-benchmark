"""The bound on a single forwarded call.

Unbounded is the MCP client's default and it is the wrong one here: a server
that accepts ``tools/call`` and then loses the response leaves the session
blocked with no way out, so the episode burns the rest of its budget in silence
and is filed as an agent timeout. Observed against the remote server as a 900s
episode whose call log stops mid-run after 35s of server time.
"""

from datetime import timedelta

import pytest

from okn_benchmark.upstream import Upstream, UpstreamError


class RecordingSession:
    """Captures what :meth:`Upstream.call` passed down to the MCP client."""

    def __init__(self):
        self.seen = None

    async def call_tool(self, name, arguments=None, read_timeout_seconds=None):
        self.seen = read_timeout_seconds
        return "result"


def upstream(**kwargs):
    session = RecordingSession()
    return session, Upstream(
        session=session,  # type: ignore[arg-type]
        tools=[],
        instructions="",
        server_info={},
        **kwargs,
    )


async def test_a_forwarded_call_carries_the_read_timeout():
    session, up = upstream(call_timeout_s=120.0)
    await up.call("get_descendants", {"uri": "x"})
    assert session.seen == timedelta(seconds=120.0)


async def test_an_unset_timeout_stays_unset_rather_than_becoming_zero():
    # None means "wait forever" to the client; timedelta(0) would mean "give up
    # at once". Collapsing the two would turn every call into a failure.
    session, up = upstream()
    await up.call("query", {"q": "x"})
    assert session.seen is None


async def test_the_result_is_returned_unmodified():
    _, up = upstream(call_timeout_s=5.0)
    assert await up.call("query", {"q": "x"}) == "result"


@pytest.mark.parametrize("seconds", [0.5, 30.0, 900.0])
async def test_the_bound_is_whatever_it_was_given(seconds):
    session, up = upstream(call_timeout_s=seconds)
    await up.call("query", {})
    assert session.seen == timedelta(seconds=seconds)


# --- a session that has been lost -------------------------------------------


async def test_a_lost_session_refuses_rather_than_reaching_a_dead_connection():
    session, up = upstream(call_timeout_s=120.0)
    up.lost = "UpstreamError: could not reach http"

    with pytest.raises(UpstreamError, match="could not reach http"):
        await up.call("query", {"q": "x"})
    # And it never touched the connection, which is the point: the socket is
    # gone, so calling through it would hang rather than fail.
    assert session.seen is None


async def test_a_live_session_is_unaffected():
    session, up = upstream(call_timeout_s=120.0)
    assert up.lost is None
    await up.call("query", {"q": "x"})
    assert session.seen == timedelta(seconds=120.0)
