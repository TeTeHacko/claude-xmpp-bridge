# claude-xmpp-bridge

[![CI](https://github.com/TeTeHacko/claude-xmpp-bridge/actions/workflows/ci.yml/badge.svg)](https://github.com/TeTeHacko/claude-xmpp-bridge/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

XMPP bridge for [Claude Code](https://claude.ai/claude-code) and [OpenCode](https://opencode.ai) — route messages between your Jabber/XMPP client and AI coding sessions running in GNU Screen or tmux.

## Quick Start

```bash
# 1. Install
pip install git+https://github.com/TeTeHacko/claude-xmpp-bridge.git

# 2. Run the setup wizard
claude-xmpp-bridge-setup

# 3. Start the bridge
systemctl --user start claude-xmpp-bridge

# 4. Enable on boot
systemctl --user enable claude-xmpp-bridge

# 5. Test
claude-xmpp-notify "Hello from bridge!"
```

## Features

- **Persistent XMPP bot** — stays connected, routes messages to/from coding sessions
- **Multi-tool support** — Claude Code and OpenCode can run simultaneously in the same project directory
- **Session management** — register multiple sessions, switch between them with `/1`, `/2`, …
- **Multiplexer support** — GNU Screen and tmux backends; reliable background-window delivery
- **Inter-agent communication** — agents relay messages to each other via socket commands (`relay`, `broadcast`) or MCP tools; all traffic is forwarded to the XMPP observer
- **MCP server** — exposes bridge as Model Context Protocol tools on port 7878 so agents can send/receive messages without screen relay
- **Agent state tracking** — agents report idle/running state; `/list` shows `🟢`/`🔵` icons and plugin version
- **Permission notifications** — receive informative XMPP alerts when AI requests permission to run commands
- **Notifications** — receive task completions, errors, and other events with session icon + window ID prefix
- **Configurable messages** — English default, easily translatable (Czech, German, Polish, Slovak included)
- **SQLite persistence** — sessions survive bridge restarts; stable `/list` numbering across session restarts
- **Secure** — credentials file permission checks, input validation, socket permissions, optional socket token auth
- **Audit log** — structured JSON Lines event log for SIEM integration (journald or rotating file)
- **Setup wizard** — interactive `claude-xmpp-bridge-setup` configures everything including OpenCode

## System Dependencies

| Dependency | Required | Purpose |
|------------|----------|---------|
| Python 3.11+ | yes | Runtime |
| `jq` | yes | JSON processing in Claude Code hook scripts |
| GNU Screen or tmux | yes | Terminal multiplexer for message delivery |
| systemd (user) | optional | Service management |

## Installation

```bash
pip install git+https://github.com/TeTeHacko/claude-xmpp-bridge.git
```

Or install from source:

```bash
git clone https://github.com/TeTeHacko/claude-xmpp-bridge.git
cd claude-xmpp-bridge
pip install -e ".[dev]"
```

### Requirements

- Python 3.11+
- An XMPP account for the bot (e.g., `notify-bot@example.com`)
- GNU Screen or tmux
- `jq` — required by Claude Code hook scripts (see `examples/hooks/`)

## Configuration

### Setup wizard (recommended)

```bash
claude-xmpp-bridge-setup
```

The wizard walks through all configuration steps: credentials, config file, XMPP test, Claude Code hook installation, OpenCode plugin installation, systemd service, and notification switches.

The OpenCode plugin is installed as a **symlink** to the canonical source, so
`pipx upgrade` automatically propagates plugin updates.

If you install the OpenCode plugin without selecting `bridge-daemon`, the wizard
prints a reminder to set `XMPP_BRIDGE_MODE=title-only` in your environment, so
you keep Screen/tmux title indicators without any bridge/MCP traffic.

Use `--test-only` to just verify XMPP connectivity:

```bash
claude-xmpp-bridge-setup --test-only
```

### Manual configuration

#### Credentials

Create a credentials file with your XMPP bot password:

```bash
mkdir -p ~/.config/claude-xmpp-bridge
echo 'YOUR_XMPP_PASSWORD' > ~/.config/claude-xmpp-bridge/credentials
chmod 600 ~/.config/claude-xmpp-bridge/credentials
```

#### Config file (optional)

Create `~/.config/claude-xmpp-bridge/config.toml`:

```toml
jid = "notify-bot@example.com"
recipient = "you@example.com"
# credentials = "~/.config/claude-xmpp-bridge/credentials"  # default
# socket_path = "~/.claude/bridge.sock"  # default
# db_path = "~/.claude/bridge.db"  # default
# messages_file = "/path/to/messages_cs.toml"  # optional
```

#### Environment variables

| Variable | Description |
|----------|-------------|
| `CLAUDE_XMPP_JID` | Bot XMPP JID |
| `CLAUDE_XMPP_RECIPIENT` | Your XMPP JID |
| `CLAUDE_XMPP_CREDENTIALS` | Path to credentials file |
| `CLAUDE_XMPP_SOCKET` | Unix socket path |
| `CLAUDE_XMPP_DB` | SQLite database path |
| `CLAUDE_XMPP_MESSAGES` | Messages TOML file path |
| `CLAUDE_XMPP_SOCKET_TOKEN` | Shared secret for socket authentication |
| `CLAUDE_XMPP_AUDIT_LOG` | Audit log destination (`journald` or file path) |
| `CLAUDE_XMPP_SMTP_HOST` | SMTP relay hostname or IP (empty = disabled) |
| `CLAUDE_XMPP_SMTP_PORT` | SMTP relay port (default: 25) |
| `CLAUDE_XMPP_EMAIL_THRESHOLD` | Email relay character threshold (default: 4000) |
| `CLAUDE_XMPP_SMTP_STARTTLS` | SMTP STARTTLS mode: `auto` (default), `always`, or `never` |

Configuration priority: CLI flags > environment variables > config.toml > defaults.

### Socket token authentication

To prevent unauthorized local processes from interacting with the bridge socket, set a shared secret:

```toml
# config.toml
socket_token = "your-random-secret"
```

Or via environment variable:

```bash
export CLAUDE_XMPP_SOCKET_TOKEN="your-random-secret"
```

Or store it in a dedicated file (must be `chmod 600`):

```bash
echo 'your-random-secret' > ~/.config/claude-xmpp-bridge/socket_token
chmod 600 ~/.config/claude-xmpp-bridge/socket_token
```

The client reads the token from (in order of precedence): `CLAUDE_XMPP_SOCKET_TOKEN` env var → `~/.config/claude-xmpp-bridge/socket_token` file.
The token file **must** have `0600` permissions — the client exits with an error if the file is group/other-readable.

All hook scripts read this token from `CLAUDE_XMPP_SOCKET_TOKEN` automatically.

### Audit log

The bridge emits a structured JSON Lines event log suitable for SIEM integration:

```toml
# config.toml

# Write to systemd journal (default)
audit_log = "journald"

# Write to a rotating file (10 MB × 5 backups)
audit_log = "/var/log/claude-xmpp-bridge/audit.jsonl"
```

Each record is one JSON object per line:

```json
{"ts": "2026-03-05T14:32:01.123456Z", "event": "XMPP_IN", "from_jid": "user@example.com", "allowed": true, "body": "hello", "body_len": 5, "routed_to": "session"}
```

Audited events: `BRIDGE_START`, `BRIDGE_STOP`, `XMPP_IN`, `XMPP_OUT`, `XMPP_REJECTED`, `TOKEN_REJECTED`, `SESSION_REGISTERED`, `SESSION_REPLACED`, `SESSION_LIMIT_HIT`, `SESSION_UNREGISTERED`, `SESSION_EXPIRED`, `SESSION_STATE`, `TERMINAL_SEND`, `TERMINAL_SEND_FAILED`, `ASK_QUEUED`, `ASK_ANSWERED`, `ASK_TIMEOUT`, `RELAY_SENT`, `RELAY_FAILED`, `BROADCAST_SENT`, `MCP_SEND`, `MCP_BROADCAST`, `MCP_RECEIVE`, `SOCKET_CMD`.

### Reply hooks

A reply hook lets a local program act on a short answer from you, such as
approving a purchase with `ok 3131718`, without anything being typed into an
agent session. Hooks live in `~/.config/claude-xmpp-bridge/reply_hooks.toml`
(or `$CLAUDE_XMPP_REPLY_HOOKS`), apart from `config.toml`:

```toml
[[hook]]
name = "auction-buy"
pattern = '(?i)ok\s+(\d{5,10})'          # must match the WHOLE message
spool = "~/.local/state/rfa-hetzner-auction-watch/approve"
reply = "ok {1}: handed to the auction watcher"   # {0} = message, {1}.. = groups
```

A message from the authorized recipient that fully matches `pattern` creates
an empty file named after the first capture group in `spool` (mode 0700),
answers `reply`, and is not routed anywhere else, not even to a pending ask.
The bridge only drops the file; the program watching the spool (for example a
systemd `.path` unit) checks it and does the work. Names other than plain
`[A-Za-z0-9._-]` (no leading dot) are refused. Audited as `routed_to: "reply_hook"`.
Hooks are read at start: restart the bridge after editing the file.

### Email relay

When a notification exceeds `email_threshold` characters, the bridge sends the full
message body by email via a local SMTP relay and delivers only a truncated snippet
to XMPP.  This keeps your Jabber client responsive for very large payloads (full
file contents, long diffs, etc.).

```toml
# config.toml
smtp_host = "192.168.1.1"     # SMTP relay host (empty = disabled, default)
smtp_port = 25                # SMTP relay port (default: 25)
smtp_starttls = "auto"        # TLS mode: "auto" (default), "always", or "never"
email_threshold = 4000        # trigger above this many chars (default: 4000)
```

| Env variable | Description |
|--------------|-------------|
| `CLAUDE_XMPP_SMTP_HOST` | SMTP relay hostname or IP |
| `CLAUDE_XMPP_SMTP_PORT` | SMTP relay port (default: 25) |
| `CLAUDE_XMPP_SMTP_STARTTLS` | STARTTLS mode: `auto` (default), `always`, `never` |
| `CLAUDE_XMPP_EMAIL_THRESHOLD` | Character threshold for email relay (default: 4000) |

In `auto` mode (default), STARTTLS is used automatically for non-localhost SMTP hosts
(`localhost`, `127.0.0.1`, `::1` are excluded).  Use `always` to force STARTTLS even
on localhost, or `never` to disable it entirely.

Both sender and recipient are set to `recipient` (the bridge sends email to you
from itself).  The SMTP relay must accept unauthenticated connections from localhost.

Every outgoing XMPP message is recorded as a `XMPP_OUT` audit event with
`email_relay: true/false` so you can diagnose delivery in `journalctl`.

## Usage

### Start the bridge

```bash
claude-xmpp-bridge --jid notify-bot@example.com --recipient you@example.com
```

Or with a config file, just:

```bash
claude-xmpp-bridge
```

### XMPP commands

Send these from your Jabber client to the bot:

| Command | Description |
|---------|-------------|
| `/list` or `/l` | List active sessions with state (`🟢` idle / `🔵` running) and plugin version |
| `/N message` | Send message to session #N |
| `/help` | Show help |
| _plain text_ | Send to last active session |
| _reply hook match_ | Handed to a local program through a spool directory (see below) |

Sessions are shown with a tool tag: `[screen]`, `[tmux]`, `[🧠screen]` (OpenCode), `[read-only]`.
The active session is marked with `*`.

### Standalone tools

```bash
# Send a notification (direct XMPP, no bridge needed)
claude-xmpp-notify "Build completed"
echo "Pipeline failed" | claude-xmpp-notify

# Send and wait for reply
# When the bridge is running, ask is routed through it (FIFO queue, no extra XMPP connection).
# Falls back to a direct XMPP connection when the bridge is not running.
reply=$(claude-xmpp-ask "Deploy to production? (y/n)" --timeout 300)

# Client (communicates with running bridge)
claude-xmpp-client send "Hello"
claude-xmpp-client register '{"session_id":"abc","sty":"12345.pts-0","window":"0","project":"/home/user/project","backend":"screen"}'
claude-xmpp-client unregister abc
claude-xmpp-client notify '{"session_id":"abc","message":"Task completed"}'
claude-xmpp-client ping                             # exit 0 if bridge is running, 1 otherwise
claude-xmpp-client list                             # list all registered sessions as JSON
claude-xmpp-client relay --to SESSION_ID "message"  # send message to a specific session
claude-xmpp-client broadcast --session-id SELF_ID "message"  # send to all other sessions
claude-xmpp-client delegate --to SESSION_ID "task description"  # delegate a task to another agent
claude-xmpp-client task-result TASK_ID completed "result text"  # report task result
claude-xmpp-client list-tasks --session-id SID --role from      # list delegated tasks
claude-xmpp-client state '{"session_id":"abc","state":"idle"}'  # report agent state
```

### systemd service

The setup wizard installs a **symlink** to the unit file, so upgrades are automatic:

```bash
claude-xmpp-bridge-setup
```

Or manually:
```bash
mkdir -p ~/.config/systemd/user
ln -sf "$(python3 -c "import claude_xmpp_bridge, pathlib; print(pathlib.Path(claude_xmpp_bridge.__file__).resolve().parent.parent.parent / 'examples' / 'systemd' / 'claude-xmpp-bridge.service')")" \
    ~/.config/systemd/user/claude-xmpp-bridge.service
systemctl --user daemon-reload
systemctl --user enable --now claude-xmpp-bridge
```

## Inter-agent Communication

Multiple AI agents running in different sessions can communicate with each other through the bridge. All inter-agent traffic is forwarded to the human observer's XMPP client as structured JSON:

```json
{"type": "relay", "mode": "nudge", "from": "sender_id", "to": "target_id", "message": "...", "ts": 1741612800.123}
{"type": "broadcast", "mode": "screen", "from": "sender_id", "to": ["id1", "id2"], "message": "...", "ts": 1741612800.123}
```

MCP server relay messages also include a `"message_id"` field. All other XMPP messages (notify, ask, response, system) remain plain text.

When relay/broadcast traffic is delivered to an agent, the bridge wraps it in a signed, clearly generated envelope:

```text
[bridge-generated message]
{"type":"relay","generated":true,"v":2,"origin":"agent","from":"ses_A","from_label":"w4","from_verified":false,"to":"ses_B","mode":"screen","message_id":"abc123def456","ts":1741612800.123,"verify":"claude-xmpp-client verify abc123def456","sig":"…"}

hello from another agent
```

#### Message authenticity

Text injected into a terminal looks exactly like human input to the agent, and any process running as your user can type into a screen window. Treat every bridge-delivered instruction as untrusted until verified:

- **`origin`** is the channel the bridge received the text on. `human` means XMPP from the configured `recipient` JID. `agent` means the socket or MCP, i.e. any local process. An agent can never produce `human`.
- **`from` / `from_label`** are declared by the sender and are **not verified** (`from_verified: false`).
- **`sig`** is an HMAC over the metadata and body with a key only the bridge holds (`bridge-signing.key` next to the DB, `0600`). An envelope is passed through unchanged only with a valid signature. A body that merely *looks* like an envelope is wrapped again, and look-alike lines (`[bridge…`, `[via XMPP…`) are quoted with `│ `.
- **Human XMPP input** is marked `[via XMPP id=<id>] ` and recorded too.
- **Verify** any message id with `claude-xmpp-client verify <id>` or the MCP tool `verify_message`. Either returns the origin, the declared sender and the exact body the bridge delivered. `found: false` (CLI exit code 3) means the bridge never sent it. Records are kept for 7 days.

### Socket protocol

```bash
# Send a message to one specific session (by session_id, index, or project path prefix)
claude-xmpp-client relay --to SESSION_ID "message"

# Send a message to all other sessions
claude-xmpp-client broadcast --session-id MY_SESSION_ID "message"

# List all registered sessions (returns JSON)
claude-xmpp-client list

# Show what the bridge really delivered under a message id (origin, sender, body)
claude-xmpp-client verify MESSAGE_ID

# Get one session's coordination context
claude-xmpp-client get-context ses_abc123_w4

# Report agent state (idle / running)
claude-xmpp-client state '{"session_id":"abc","state":"idle"}'

# Reply to the last remembered agent sender for your session
claude-xmpp-client reply-last ses_abc123_w4 "ACK"

# List, add, update, remove todos
claude-xmpp-client list-todos ses_abc123_w4
claude-xmpp-client replace-todos '{"session_id":"ses_abc123_w4","todos":[{"content":"Refactor parser","status":"pending","priority":"high"}]}'
# For concurrent agents, pass expected_version from get-context/list output
claude-xmpp-client replace-todos '{"session_id":"ses_abc123_w4","expected_version":3,"todos":[{"content":"Refactor parser","status":"pending","priority":"high"}]}'
claude-xmpp-client add-todo ses_abc123_w4 "Refactor parser" --priority high
claude-xmpp-client update-todo ses_abc123_w4 abc123def456 --status completed --expected-version 4
claude-xmpp-client remove-todo ses_abc123_w4 abc123def456

# Acquire and release bridge-native file locks
claude-xmpp-client acquire-lock ses_abc123_w4 src/app.py --reason "editing"
claude-xmpp-client release-lock ses_abc123_w4 src/app.py
claude-xmpp-client cleanup-locks --project /home/user/project

# Task delegation
claude-xmpp-client delegate --to ses_abc123_w5 "Run integration tests"
claude-xmpp-client delegate --to ses_abc123_w5 "Deploy to staging" --context "Use the staging branch"
claude-xmpp-client task-result abc123def456 completed "All 42 tests passed"
claude-xmpp-client task-result abc123def456 failed "Timeout after 60s"
claude-xmpp-client list-tasks
claude-xmpp-client list-tasks --session-id ses_abc123_w4 --role from --status pending
```

### MCP server (port 7878)

The bridge also exposes an HTTP MCP server on port 7878 (streamable-HTTP transport). Agents with MCP tool access can use it without any shell commands:

| Tool | Description |
|------|-------------|
| `send_message(to, message, screen=True, nudge=False, sender_session_id="")` | Deliver a message to a session; `screen=False` enqueues to inbox only; `nudge=True` sends only a CR to wake the agent (message stored in inbox, delivered on next `session.idle`); pass `sender_session_id` so the recipient can reply directly to the originating agent; if omitted, the MCP server reuses the same caller's last known `session_id` from earlier session-scoped tool calls, keyed by FastMCP `client_id` and streamable-HTTP `mcp-session-id` when available |
| `broadcast_message(message, sender_session_id)` | Deliver to all sessions except sender |
| `receive_messages(session_id)` | Drain inbox — returns `list[dict]` with keys: `text`, `from_session`, `from_label`, `source_type`, `message_type`, `message_id`, `ts`, `type`; bridge-generated envelopes are automatically stripped |
| `list_sessions()` | Enumerate all sessions with metadata, state/mode, last_seen/idle_seconds, last_agent_sender, plugin version, sty/window, and inbox/todo/lock counts |
| `reply_to_last_sender(session_id, message, nudge=True)` | Reply to the last non-null relay sender remembered for this session; the bridge learns it from `receive_messages(session_id)` and sends the reply back agent-to-agent |
| `get_session_context(session_id)` | Return one session's metadata, todos, bridge-native file locks, and coordination counters, including `todos_version`, `last_agent_sender`, `last_seen`, and `idle_seconds` |
| `list_todos(session_id)` | Return the stored todo list for one session |
| `replace_todos(session_id, todos, expected_version=None)` | Atomically replace the stored todo list for one session; pass `expected_version` from `get_session_context`/`list_sessions` to reject stale writes |
| `add_todo(session_id, content, status="pending", priority="medium", expected_version=None)` | Append one todo item and return its `todo_id` and new `todos_version`; optional optimistic-lock version check |
| `update_todo(session_id, todo_id, ..., expected_version=None)` | Update one todo item by id and return the updated item plus new `todos_version`; optional optimistic-lock version check |
| `remove_todo(session_id, todo_id, expected_version=None)` | Remove one todo item by id and return the new `todos_version`; optional optimistic-lock version check |
| `delegate_task(to, description, context="", sender_session_id="", nudge=True)` | Delegate a task to another agent; creates a tracked task record, delivers a `task_request` message to the target, and sends an XMPP notification |
| `report_task_result(task_id, status, result="", sender_session_id="", nudge=True)` | Report the result of a delegated task; updates the tracked record, delivers a `task_result` message to the delegator, and sends an XMPP notification |
| `list_delegated_tasks(session_id="", role="both", status="")` | List tracked delegated tasks, optionally filtered by session, role (`from`/`to`/`both`), and status |
| `acquire_file_lock(session_id, filepath, project="", reason="")` | Acquire a bridge-native file lock for a session; returns the current owner on conflict |
| `release_file_lock(session_id, filepath, force=False)` | Release a bridge-native file lock owned by a session |
| `list_file_locks(project="", include_stale=True)` | List bridge-native file locks plus legacy lock hints from `~/.claude/working`, optionally filtered by project and/or hiding stale locks |
| `cleanup_stale_locks(project="")` | Remove stale bridge-native and legacy file locks whose `session_id` is no longer active |

**Authentication:** When `socket_token` is configured, the MCP server requires a `Authorization: Bearer <token>` header on every request. Unauthenticated requests receive 401 Unauthorized. The OpenCode plugin reads the token from `~/.config/claude-xmpp-bridge/socket_token` (or `CLAUDE_XMPP_SOCKET_TOKEN` env var) automatically.

**Session ownership:** Tools that operate on a specific session (`receive_messages`, `replace_todos`, `add_todo`, `update_todo`, `remove_todo`, `list_todos`, `get_session_context`, `acquire_file_lock`, `release_file_lock`, `reply_to_last_sender`) verify that the calling MCP client is bound to the target session. An agent cannot drain another agent's inbox or manipulate another agent's todos/locks. Cross-session tools (`send_message`, `broadcast_message`, `delegate_task`, `list_sessions`, `list_file_locks`) are unrestricted.

**Rate limiting:** Socket requests are limited to 300 per minute per session (or per anonymous client). MCP tool calls are limited to 600 per minute per MCP client. When the limit is exceeded, the request returns a rate-limit error with a `retry_after` value in seconds.

**Message size limit:** Messages sent via `send_message`, `broadcast_message`, and `delegate_task` are limited to 1,000,000 characters (1 MB). Oversized messages are rejected with an error.

**Task state transitions:** `report_task_result` enforces valid state transitions: `pending` → `accepted`/`completed`/`failed`/`cancelled`; `accepted` → `completed`/`failed`/`cancelled`. Terminal states (`completed`, `failed`, `cancelled`) reject further changes. Invalid transitions return a `ValueError`.

Configure the MCP port:

```toml
# config.toml
mcp_port = 7878   # set to 0 to disable
```

Or via CLI / env:

```bash
claude-xmpp-bridge --mcp-port 7878
CLAUDE_XMPP_MCP_PORT=7878 claude-xmpp-bridge
```

## Claude Code Integration

See [`examples/hooks/`](examples/hooks/) for Claude Code hook configurations that automatically:

- Register/unregister sessions on start/stop
- Forward notifications via XMPP
- Ask for permission approval via XMPP
- Send task completion notices
- Deliver bridge messages through hooks instead of typing them into the terminal (see below)

### Message delivery through hooks (v0.11.0)

Typing messages into a screen window was unreliable. Screen drops long `-X` commands and still reports success, Claude Code swallows the Enter that ends a paste, injected text can land in a half-typed prompt, and the agent cannot tell it from the user's typing. Sessions registered with `plugin_version` containing `inbox` (`hook+inbox`, set by `session-start-register.sh`) are served through the bridge inbox instead:

| agent state | delivered by | what is typed into the terminal |
| --- | --- | --- |
| running a turn | `PostToolUse` hook (`additionalContext`, between two tool calls) | nothing |
| finishing a turn | `Stop` hook (`decision: block` with the messages as reason) | nothing |
| idle, waiting for the user | `UserPromptSubmit` hook after a short trigger line (`hook_trigger` message) | only the trigger line, which carries no content |

All three hooks run `claude-xmpp-client hook <Event>`. It takes about 70 ms, never fails the agent (any error means exit 0 with no output) and acknowledges messages only after printing them. The agent state (`running` / `idle`) comes from the same hooks. The trigger is never typed into a running session, and so never into a permission prompt. If no hook picks a message up, the bridge sends an XMPP alert: after 90 s for an idle session, or after 15 min for a running one, since a long tool call delays the next hook. It sends at most one alert per session per 15 min. Sessions registered as plain `hook` keep the screen path until their first hook call, which upgrades them to `+inbox`. Claude Code picks up new hooks in running sessions too.

Activation order matters: install the three hooks in `~/.claude/settings.json` **before** switching `session-start-register.sh` to `hook+inbox`. Otherwise new sessions get messages queued that nothing reads.

### Hook Input JSON Schemas

Each hook receives JSON on stdin. Here are the fields available per event:

#### SessionStart

```json
{
  "session_id": "abc123",
  "cwd": "/home/user/project"
}
```

#### SessionEnd

```json
{
  "session_id": "abc123",
  "cwd": "/home/user/project"
}
```

#### Notification

```json
{
  "session_id": "abc123",
  "cwd": "/home/user/project",
  "notification_type": "tool_error",
  "title": "Error",
  "message": "Command failed with exit code 1"
}
```

#### PermissionRequest

```json
{
  "session_id": "abc123",
  "cwd": "/home/user/project",
  "tool_name": "Bash",
  "tool_input": {
    "command": "rm -rf /tmp/build",
    "description": "Clean build directory"
  },
  "permission_suggestions": [
    {"type": "allow_tool", "tool_name": "Bash", "prefix": "rm -rf /tmp/build"}
  ]
}
```

#### TaskCompleted

```json
{
  "session_id": "abc123",
  "cwd": "/home/user/project",
  "task_subject": "Fix authentication bug"
}
```

#### Stop

```json
{
  "session_id": "abc123",
  "cwd": "/home/user/project",
  "last_assistant_message": "Done! All tests pass."
}
```

## OpenCode Integration

See [`examples/opencode/`](examples/opencode/) for an OpenCode plugin that provides the same functionality as the Claude Code hooks:

- Renames the GNU Screen/tmux window with traffic-light state indicator on startup
- Debounces Screen title updates and avoids title redraws on every tool call, reducing TUI artefacts in GNU Screen
- Registers/unregisters sessions automatically
- Sends last assistant message via XMPP on `session.idle` (switch: `notify-enabled`)
- Sends informative XMPP notification when AI requests permission (`permission.asked`) — approval still happens in the TUI (switch: `ask-enabled`)
- Reports agent state (`idle`/`running`) to the bridge for `/list` display
- Polls MCP inbox on `session.idle` and every 30 s — injects pending inter-agent messages into the session, reusing the current MCP `mcp-session-id` between polls to avoid redundant `initialize` requests
- Falls back to a quiet degraded mode when the bridge is down — suppresses repeated failed bridge calls during idle events and retries recovery in the background
- Supports `XMPP_BRIDGE_MODE=title-only` for title/status indicators without any bridge/MCP traffic
- Logs bridge/plugin warnings, errors, and caught handler exceptions via OpenCode's structured plugin log instead of dumping raw diagnostics into the terminal, captures bridge CLI/helper stderr internally so expected client or helper failures do not print into the OpenCode TUI, and skips optional helper commands entirely when they are unavailable

Window title traffic-light states:

| Title | Meaning |
|-------|---------|
| `🧠🟢 project` | idle — waiting for input |
| `🧠🔵 project` | running — model generating output |
| `🧠🔴 project` | requires interaction — permission dialog open in TUI |

OpenCode plugin environment variables:

| Variable | Description |
|----------|-------------|
| `XMPP_BRIDGE_REREG_INTERVAL_MS` | Override periodic re-register interval (default: 90000 ms) |
| `XMPP_BRIDGE_TITLE_DEBOUNCE_MS` | Debounce Screen title updates to reduce redraw artefacts (default: 750 ms) |
| `XMPP_BRIDGE_RETRY_MS` | Cooldown after bridge/MCP outages to suppress repeated expected errors (default: 60000 ms) |
| `XMPP_BRIDGE_LOG_THROTTLE_MS` | Throttle repeated plugin warning/error log entries with the same key (default: 30000 ms) |
| `XMPP_BRIDGE_MODE` | Set to `title-only` to disable all bridge/MCP traffic and keep only title indicators |
| `XMPP_BRIDGE_DISABLE_WHEN_MISSING` | Set to `1` to auto-switch into `title-only` mode if bridge startup calls fail |

### Install

The setup wizard handles installation automatically (Step 5):

```bash
claude-xmpp-bridge-setup
```

The wizard creates a **symlink** at `~/.config/opencode/plugins/xmpp-bridge.js`
pointing to the canonical plugin source. This means `pipx upgrade` automatically
propagates plugin updates — no manual re-setup required.

If you install without selecting `bridge-daemon`, the wizard prints a reminder to
set `XMPP_BRIDGE_MODE=title-only` in your environment for title-only indicators.

Or manually:

```bash
mkdir -p ~/.config/opencode/plugins
ln -sf "$(python3 -c "import sysconfig; print(sysconfig.get_path('data'))")/share/claude-xmpp-bridge/opencode/plugins/xmpp-bridge.js" \
    ~/.config/opencode/plugins/xmpp-bridge.js
```

Merge the permission config into `~/.config/opencode/opencode.json`:

```json
{
  "permission": {
    "bash": "ask",
    "edit": "ask"
  }
}
```

### Coexistence with Claude Code

Claude Code and OpenCode sessions in the **same project directory coexist** — the bridge tracks them separately and neither evicts the other. In `/list` output, OpenCode sessions are distinguished by the `🧠` prefix (e.g., `[🧠screen]`).

### Session registration payload

The OpenCode plugin registers sessions with `source: "opencode"` and reports a build-aware plugin ref:

```json
{
  "session_id": "ses_abc123_w4",
  "sty": "12345.pts-0.hostname",
  "window": "4",
  "project": "/home/user/project",
  "backend": "screen",
  "source": "opencode",
  "plugin_version": "0.7.43+abc1234"
}
```

When such a value is shown in `/list`, the bridge displays the compact build suffix
(`@abc1234`) instead of the full semantic version string.

For direct agent-to-agent replies, use the sender's `BRIDGE_SESSION_ID` as
`sender_session_id` when calling MCP `send_message(...)`. The generated relay
metadata will then include a non-null `from` field. As a fallback, the MCP
server also remembers the caller's most recent `session_id` from prior
session-scoped tool calls such as `receive_messages(session_id)` or
`reply_to_last_sender(session_id, ...)`, so later sends from the same MCP
caller can still preserve sender identity if `sender_session_id` is omitted.

On the receiving side, call `receive_messages(session_id)` first; the bridge will
remember the latest non-null sender as `last_agent_sender`. Agents can then use
`reply_to_last_sender(session_id, message)` to respond directly to that sender
without manually parsing the relay envelope or copying session IDs around.

### Agent identity environment variables

After registration, the plugin exports the following variables to `process.env`, which are inherited by all bash tools the agent spawns:

| Variable | Example value | Description |
|----------|--------------|-------------|
| `BRIDGE_SESSION_ID` | `ses_abc123_w4` | Full bridge session ID (with `_wN` suffix) |
| `BRIDGE_WINDOW` | `4` | Screen window number (reliable, read from `/proc/ppid/environ`) |
| `WINDOW` | `4` | Corrected `$WINDOW` (overrides any wrong inherited value) |

Agents can use `env | grep BRIDGE_SESSION` in a bash tool to discover their own identity.

## Security Sandbox (Optional)

To further secure your AI coding sessions against accessing sensitive files in your home directory (e.g., `~/.ssh`, `~/.aws`), you can run Claude Code or OpenCode inside a restricted **Bubblewrap sandbox**.

See [`examples/sandbox/README.md`](examples/sandbox/README.md) for details. The `claude-xmpp-bridge-setup` wizard offers to install this wrapper automatically.

## Custom messages

Copy one of the example locale files and customize:

```bash
claude-xmpp-bridge --messages /path/to/messages_cs.toml
```

Available locales: `en` (default), `cs`, `de`, `pl`, `sk`.

## Debugging

### Check bridge status

```bash
systemctl --user status claude-xmpp-bridge
```

### View logs

```bash
journalctl --user -u claude-xmpp-bridge -f
```

### Test XMPP connectivity

```bash
claude-xmpp-bridge-setup --test-only
```

### Verbose logging

```bash
# Debug logging (all components)
claude-xmpp-bridge --verbose

# Same for notify and ask
claude-xmpp-notify --verbose "test"
```

### Inspect socket communication

```bash
echo '{"cmd":"send","message":"test"}' | socat - UNIX-CONNECT:~/.claude/bridge.sock
```

### Common issues

- **Bridge won't start — "already running"**: A stale socket may remain after a crash. Remove it: `rm ~/.claude/bridge.sock`
- **Missing credentials**: Run `claude-xmpp-bridge-setup` or create `~/.config/claude-xmpp-bridge/credentials` manually
- **XMPP auth failure**: Check JID and password; run with `--verbose` to see connection details
- **Messages not delivered**: Ensure ports 5222/5269 are open, or that DNS SRV records resolve
- **Socket permission denied**: Ensure the client runs as the same user as the bridge
- **Text appears in Claude Code prompt but Enter is not submitted**: Upgrade to the latest version — a regression in GNU Screen message delivery (using `paste` instead of `stuff`) was fixed

## Development

```bash
git clone https://github.com/TeTeHacko/claude-xmpp-bridge.git
cd claude-xmpp-bridge
pip install -e ".[dev]"

# Run tests
pytest

# Run tests with coverage
pytest --cov=src/claude_xmpp_bridge --cov-report=term-missing

# Lint
ruff check src/ tests/

# Type check
mypy src/
```

CI runs automatically on every push and pull request via GitHub Actions
(`.github/workflows/ci.yml`), testing Python 3.11, 3.12 and 3.13.

## License

MIT
