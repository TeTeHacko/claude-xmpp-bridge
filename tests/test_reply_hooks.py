"""Reply hooks: a matching XMPP message drops a spool file instead of being routed."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from helpers import make_slixmpp_message as _msg

from claude_xmpp_bridge.bridge import XMPPBridge
from claude_xmpp_bridge.config import Config, ReplyHook, load_reply_hooks


def _config(tmp_path: Path, hooks: tuple[ReplyHook, ...]) -> Config:
    return Config(
        jid="bot@example.com",
        password="secret",
        recipient="user@example.com",
        socket_path=tmp_path / "test.sock",
        db_path=tmp_path / "test.db",
        messages_file=None,
        reply_hooks=hooks,
    )


def _hook(spool: Path) -> ReplyHook:
    return ReplyHook(name="buy", pattern=re.compile(r"(?i)ok\s+(\d{5,10})"), spool=spool, reply="ok {1}: handed over")


@pytest.fixture
def bridge_and_cb(tmp_path):
    captured: dict = {}
    with patch("claude_xmpp_bridge.bridge.XMPPConnection") as MockXMPP:
        conn = MagicMock()
        conn.connected = asyncio.Event()
        conn.on_message.side_effect = lambda cb: captured.__setitem__("cb", cb)
        MockXMPP.return_value = conn
        spool = tmp_path / "spool"
        bridge = XMPPBridge(_config(tmp_path, (_hook(spool),)))
        bridge._xmpp_send = MagicMock()  # type: ignore[method-assign]
        yield bridge, captured["cb"], spool


async def test_match_drops_spool_file_and_replies(bridge_and_cb):
    bridge, cb, spool = bridge_and_cb
    with patch.object(bridge, "_send_to_session") as to_session:
        await cb(_msg("user@example.com", "OK 3131718"))
    assert (spool / "3131718").is_file()
    assert oct(spool.stat().st_mode & 0o777) == "0o700"
    bridge._xmpp_send.assert_called_once_with("ok 3131718: handed over")
    to_session.assert_not_called()


async def test_no_match_is_routed_normally(bridge_and_cb):
    bridge, cb, spool = bridge_and_cb
    with patch.object(bridge, "_send_to_session") as to_session:
        await cb(_msg("user@example.com", "ok"))
        await cb(_msg("user@example.com", "ok 3131718 please"))
    assert not spool.exists()
    assert to_session.call_count == 2


async def test_hook_wins_over_pending_ask(bridge_and_cb):
    bridge, cb, spool = bridge_and_cb
    fut: asyncio.Future[str] = asyncio.get_running_loop().create_future()
    bridge._ask_queue.append(MagicMock(future=fut))
    await cb(_msg("user@example.com", "ok 12345"))
    assert (spool / "12345").is_file()
    assert not fut.done()


async def test_unauthorized_sender_does_nothing(bridge_and_cb):
    bridge, cb, spool = bridge_and_cb
    await cb(_msg("evil@example.com", "ok 3131718"))
    assert not spool.exists()


async def test_unsafe_name_refused(tmp_path):
    with patch("claude_xmpp_bridge.bridge.XMPPConnection"):
        hook = ReplyHook(name="any", pattern=re.compile(r"go (.+)"), spool=tmp_path / "s", reply="{1}")
        bridge = XMPPBridge(_config(tmp_path, (hook,)))
    assert "refused" in (bridge._run_reply_hook("go ../x") or "")
    assert "refused" in (bridge._run_reply_hook("go .hidden") or "")
    assert not (tmp_path / "s").exists()


def test_load_reply_hooks(tmp_path):
    f = tmp_path / "reply_hooks.toml"
    f.write_text(
        '[[hook]]\nname = "buy"\npattern = \'(?i)ok\\s+(\\d+)\'\nspool = "~/spool"\nreply = "ok {1}"\n'
    )
    (h,) = load_reply_hooks(f)
    assert h.name == "buy" and h.pattern.fullmatch("OK 42") and h.spool == Path("~/spool").expanduser()
    assert load_reply_hooks(tmp_path / "missing.toml") == ()


@pytest.mark.parametrize(
    "body",
    [
        '[[hook]]\npattern = "x"\nspool = "/tmp/s"\n',  # no capture group
        '[[hook]]\npattern = "(x"\nspool = "/tmp/s"\n',  # invalid regex
        '[[hook]]\npattern = "(x)"\nspool = "rel"\n',  # relative spool
        '[[hook]]\nspool = "/tmp/s"\n',  # no pattern
    ],
)
def test_load_reply_hooks_rejects_bad(tmp_path, body):
    f = tmp_path / "reply_hooks.toml"
    f.write_text(body)
    with pytest.raises(SystemExit):
        load_reply_hooks(f)
