# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.12.1] - 2026-12-11

### Fixed
- **CI red since 0.11.1: `mcp` pinned below 2.** CI installed `mcp` 2.3.0, whose `mcp.server.fastmcp` no longer has `FastMCP`/`Context`, so mypy found 55 errors in `mcp_server.py` and the tests never ran. The bridge is developed and run against `mcp` 1.26; `mcp>=1.26,<2` until the MCP server is ported to 2.x.

## [0.12.0] - 2026-12-11

### Added
- **Reply hooks** (`~/.config/claude-xmpp-bridge/reply_hooks.toml`, `$CLAUDE_XMPP_REPLY_HOOKS`). A message that fully matches a hook's pattern drops an empty file named after the first capture group into the hook's spool directory and gets the hook's reply. It is not routed to a session or to a pending ask. First use: approving a Hetzner auction purchase with `ok <id>`, which rfa-hetzner-auction-watch picks up through a systemd `.path` unit. The bridge itself never runs anything.

## [0.11.2] - 2026-10-21

### Fixed
- **False "not picked up" alerts.** A running agent takes its messages at the next `PostToolUse`/`Stop`, which can be minutes away during one long tool call. The test with the other sessions produced two XMPP alerts for a session sitting in a 3-minute wait loop, and the messages were delivered right after it. The watchdog now uses the agent state: 90 s when idle (the trigger did not work), 15 min when running. It sends at most one alert per session per 15 min, however many messages are waiting.

### Verified
- **Live test with the three other screen sessions**, which all had the hooks picked up while running. Round 1 went the old way (typed in, read back) and each session was upgraded to `+inbox` by its own next hook call. Round 2 arrived as hook output in all three: `UserPromptSubmit` after the trigger for the idle session, and `PostToolUse` for the two busy ones, with no trigger typed. All replies came back over `claude-xmpp-client relay` → hook.

## [0.11.1] - 2026-10-21

Hook delivery switched on.

### Changed
- **`session-start-register.sh` now registers `hook+inbox`.** The hooks are installed in `~/.claude/settings.json`.
- **A session that calls the `hook` socket command is upgraded to `+inbox` on that first call.** Calling it proves the hooks are there. Claude Code 2.1.296 picks up new hooks in *running* sessions, which was seen right after the settings edit (contrary to the assumption in 0.11.0), so sessions registered as plain `hook` no longer need a restart. OpenCode sessions are never upgraded.

### Fixed
- Messages that sat unread in the inbox of Claude Code sessions (relays sent with a sender id were always queued plus a bare CR, which Claude Code ignores) are now delivered by the hooks. The first `PostToolUse` after activation delivered one from 20:42.

## [0.11.0] - 2026-10-21

Deliver messages to Claude Code sessions through hooks instead of typing them into the terminal.

### Added
- **Hook delivery** for sessions registered as `hook+inbox`. Messages wait in the bridge inbox. `PostToolUse` hands them over between tool calls (`additionalContext`), `Stop` blocks the end of a turn with them, and an idle session gets a short content-free trigger line (`hook_trigger`) followed by `UserPromptSubmit` context. Verified on a throwaway Claude Code 2.1.296 session, both by hand and end to end through the bridge: long message to an idle session, and a message to a busy session picked up mid-work with no trigger typed.
- **`claude-xmpp-client hook <Event>`**: the hook entry point. Takes about 70 ms and fails silently. Messages are read without removal and acknowledged after printing (`inbox_peek` / `inbox_ack`), so a dying hook leaves them pending.
- **Socket `hook` command**: also tracks `agent_state` (`running` from UserPromptSubmit/PostToolUse, `idle` from an empty Stop).
- **Watchdog**: re-triggers an idle session after 5 s, and sends an XMPP alert if nothing picked the message up within 90 s.

### Changed
- `_stuff_to_session` and `_nudge_session` route hook-capable sessions to the inbox path. Old `hook` sessions keep the screen path.
- `examples/hooks/settings.json` gains the three hooks. `setup` manages `UserPromptSubmit` and `PostToolUse` for removal.
- The bridge DB and its WAL/SHM files are chmod 0600 at start; they hold message bodies.

### Not changed yet
- `session-start-register.sh` still registers `hook`. Switch to `hook+inbox` only after the hooks are in `~/.claude/settings.json`.

## [0.10.0] - 2026-10-21

Make bridge-delivered messages verifiable: who sent them, and through which channel.

### Security
- **Forged envelopes passed through unchanged.** A relay body that started with a hand-made `[bridge-generated message]` header and `"generated": true` was treated as already wrapped and delivered as is, including a forged `from`. Envelopes are now HMAC-signed with a bridge-only key (`bridge-signing.key`, `0600`, created on first start). Only a validly signed envelope is passed through. Anything else is wrapped again, and look-alike lines (`[bridge…`, `[via XMPP…`) are quoted with `│ `.
- **Origin is explicit.** Envelopes carry `origin`: `agent` for the socket and MCP (any local process), or `human` for XMPP from the configured recipient. Agents cannot produce `human`. The declared sender is marked `from_verified: false`.

### Added
- **Message ledger** (`delivered_messages` table, 7-day retention): records every signed envelope the bridge delivers and every human XMPP message.
- **`verify`**: socket command, `claude-xmpp-client verify <id>` (exit code 3 when unknown) and MCP tool `verify_message`. Each returns the origin, the declared sender and the exact body the bridge delivered.
- **Human XMPP input is now marked `[via XMPP id=<id>] `** (`{id}` in `xmpp_inbound_prefix`), so the session can verify it.

### Changed
- Envelope format v2 (`v`, `origin`, `from_label`, `from_verified`, `verify`, `sig`). The parser still accepts v1 and reports `authentic: false` for it.
- OpenCode plugin `PLUGIN_VERSION` synced to 0.10.0 (was still 0.9.19).

## [0.9.22] - 2026-10-21

Detect lost terminal deliveries instead of logging them as sent.

### Added
- **Delivery read-back for screen sessions.** `send_text` returning True only means screen accepted the command; on 2026-10-21 that was true for every message screen silently dropped. Two seconds after each delivery the bridge now reads the window back (`screen -X hardcopy -h` into a private temp directory, deleted afterwards) and looks for the message's `message_id`, or the last 40 non-whitespace characters, comparing with all whitespace removed because the app wraps lines. If it is missing, the bridge logs a warning, writes a `TERMINAL_SEND_UNVERIFIED` audit event and sends an XMPP alert. Successful checks write `TERMINAL_SEND_VERIFIED`. It only warns and never resends, because a duplicate in an agent's prompt is worse than a visible alarm. An unreadable window is reported as unknown, not as missing.

### Changed
- **Paste markers travel inside the first and last chunk** instead of as separate `stuff` commands. A real session (busy, with a human terminal attached, load around 3) once received the start marker as a lone ESC followed by literal `[200~`. The message still submitted, but a split end marker would have left the CR inside the paste. This could not be reproduced on a throwaway session, so it is a mitigation, not a proven fix; the read-back above is what would catch a repeat.

## [0.9.21] - 2026-10-21

Fix agent-to-agent messages that silently vanished or were never submitted in GNU Screen sessions.

### Fixed
- **Long messages were dropped without any error.** GNU Screen (5.0.2) discards a `screen -X` command longer than its internal buffer but still exits 0: a `stuff` with more than 746 bytes of text delivered nothing, only the following CR arrived. The log still said `Stuffed to screen`. With the ~200-byte relay envelope, every message over roughly 550 bytes of payload was lost. `ScreenMultiplexer.send_text` now sends the text in UTF-8-safe chunks of at most 256 bytes (escaped per chunk, so at most 512 bytes per command).
- **Messages that arrived but stayed unsent in the prompt.** Claude Code treats input arriving in quick succession as one paste, and a CR inside that paste does not submit (it becomes a newline or is dropped), so a human had to press Enter. The text is now wrapped in bracketed-paste markers (`ESC[200~` … `ESC[201~`) and the CR follows the end marker. Measured on a throwaway Claude Code session: 3 of 3 messages submitted, compared with 0 of 3 for chunks 50 ms apart and 1 of 3 for a 0.3 s pause before the CR. The target application must support bracketed paste (Claude Code, OpenCode and bash readline do).

## [0.9.20] - 2026-10-02

Make human XMPP input recognisable in the terminal, and stop cutting answers at 500 characters.

### Added
- **`xmpp_inbound_prefix`** message (default `"[via XMPP] "`) — prepended to text a human sends over XMPP before it is pasted into a session (both the active-session path and `/N <text>`). Agent-to-agent relay/broadcast keep their own generated-block format. Set it to `""` in `messages_file` to disable.

### Changed
- **`examples/hooks/stop.sh`** — forwards up to 4000 characters of the last answer instead of 500. 4000 matches the default `email_threshold`: up to that the whole answer arrives over XMPP; longer ones are cut there and, with SMTP configured, mailed in full.

## [0.9.19] - 2026-05-11

Fix zombie `screen -Q title` processes that block the screen socket.

### Fixed
- **`_screen_window_alive`** — kill the subprocess on timeout instead of leaving it running. Previously, a hung `screen -Q title` process was never reaped, causing zombie `-queryA` sockets to accumulate and eventually block all screen operations.
- Clean up stale `-queryA` socket file after killing a timed-out query process.

## [0.9.18] - 2026-03-22

Universal agent icon mapping and env var normalization in the OpenCode plugin.

### Changed
- **Plugin `DEFAULT_AGENT_ICONS`** — added all custom agent keys (`🤖 VOR`, `🧠 CML`, `review-all`) alongside built-in OpenCode agents (`coder`, `architect`). Emoji-prefixed keys work as-is.
- **Plugin `normalizeForEnv()` helper** — strips emoji (Unicode `Emoji_Presentation` + `Extended_Pictographic`), trims whitespace, replaces spaces and hyphens with underscores, and uppercases. Env override now works for any agent name: `🤖 VOR` → `BRIDGE_AGENT_VOR`, `review-all` → `BRIDGE_AGENT_REVIEW_ALL`.
- **Plugin `agentIcon()` rewritten** — lookup order: env override (normalized key) → exact match in defaults → `⚪`. Previously `name.toUpperCase()` broke for emoji-prefixed names.
- **Plugin `PLUGIN_VERSION`** bumped to `"0.9.18"`.
- **README agent circles table** — added `🤖 VOR`, `🧠 CML`, `review-all`, documented env var normalization rules with examples.
- **AGENTS.md** — added `review-all` subagent to the architecture table.

## [0.9.17] - 2026-03-21

Inbox sender identification and plugin structured message formatting.

### Added
- **`from_label` in bridge inbox** — each inbox message now carries a short sender label (e.g. `"w2"` for Screen window 2, or the tmux sty name). Stored in the `inbox` SQLite table via `inbox_put()` and returned by `inbox_drain_full()`. DB migration adds the column automatically.
- **`_resolve_from_label()` helper** — added to both `bridge.py` and `mcp_server.py`. Looks up the sender session in the registry and returns the window label or sty identifier.
- **`receive_messages` returns `from_label`** — the MCP `receive_messages` tool now includes `from_label` in each returned message dict.
- **Plugin `parseInboxMessage()`** — replaces the old `parseItem` function. Parses structured inbox messages and formats TUI headers by type (`[relay from w2]`, `[broadcast from w3]`, `[task_request from w1 task:abc123]`, etc.).
- **Plugin auto-accept `task_request`** — when the plugin receives a `task_request` message, it automatically sends an `accepted` status back to the delegator via the `task-result` CLI command.
- **New tests** — `from_label` storage/retrieval in registry, DB migration for `from_label` column, `_resolve_from_label` in bridge and MCP server, `receive_messages` returning `from_label`, `enqueue` forwarding `from_label`.

### Changed
- **Plugin `PLUGIN_VERSION`** bumped to `"0.9.17"`.
- All `_nudge_session()` and `_enqueue_for_mcp()` call sites in `bridge.py` and `mcp_server.py` now pass `from_label` via `_resolve_from_label()`.

## [0.9.16] - 2026-03-22

Code review follow-up — final README documentation pass.

### Fixed
- **README: rate limiting** — documented socket (300/min) and MCP (600/min) per-client rate limits and `retry_after` error response.
- **README: message size limit** — documented the 1 MB `MAX_MESSAGE_SIZE` limit for relay/broadcast/delegate messages.
- **README: task state transitions** — documented valid `report_task_result` state transitions and terminal state rejection.
- **README: SMTP STARTTLS env var** — added `CLAUDE_XMPP_SMTP_STARTTLS` to the main environment variables table.

## [0.9.15] - 2026-03-22

Code review follow-up — test coverage gaps for socket relay/broadcast delivery.

### Added
- **12 delivery integration tests** (`TestDeliveryIntegration` in `test_bridge.py`) — relay and broadcast via `_handle_request` dispatch (with rate limiting + audit), `MAX_MESSAGE_SIZE` enforcement on relay and broadcast, token auth on relay/broadcast commands, broadcast without sender (delivers to ALL sessions), concurrent relay + broadcast, relay and broadcast inbox content verification with metadata (from_session, source_type, message_type), full socket round-trip with token auth + audit + inbox verification.

## [0.9.14] - 2026-03-22

Code review follow-up — low-priority findings (L1, L2).

### Changed
- **(L1) Deduplicate lock-reading logic** — extracted shared `locks.py` module with `short_path()`, `project_matches()`, and `read_legacy_lock_hints()`. Both `bridge.py` and `mcp_server.py` now delegate to these shared functions instead of maintaining near-identical implementations (~80 lines of duplication removed).
- **(L2) Remove dead registry methods** — removed `inbox_drain()` and `inbox_drain_with_senders()` from `SessionRegistry`. Both were superseded by `inbox_drain_full()` (v0.8.18) and no production code called them. Tests updated to use `inbox_drain_full()`.

## [0.9.13] - 2026-03-22

Code review follow-up — medium-priority findings (M4–M7).

### Added
- **(M4) SMTP STARTTLS support** — new `smtp_starttls` config option (`auto`/`always`/`never`). In `auto` mode (default), STARTTLS is used for non-localhost SMTP hosts. Configurable via TOML (`smtp_starttls`), env var (`CLAUDE_XMPP_SMTP_STARTTLS`).
- **(M7) Rate limiting** — socket requests limited to 300/min per session, MCP tool calls to 600/min per client. New `rate_limit.py` module with sliding-window `RateLimiter`. Buckets cleaned up during stale session cleanup.

### Fixed
- **(M5) SSE parsing in plugin** — `pollInbox` now accumulates all `data:` lines from SSE responses (using `.filter()` + `.join()`) instead of taking only the first `data:` line. Handles multi-line SSE events per the SSE specification.
- **(M6) Claude Code hook registration** — `session-start-register.sh` now includes `source: "claude-code"` and `plugin_version: "hook"` fields in the registration payload for feature parity with the OpenCode plugin.
- Removed remaining `prompt_async` references in plugin comments and OpenCode README.

## [0.9.12] - 2026-03-22

Code review follow-up — high-priority documentation fix (H5), medium-priority hardening (M1–M3).

### Fixed
- **(H5) README documentation update** — `/list` icons updated from stale `⏸`/`▶` to current `🟢`/`🔵`. OpenCode README agent icons table rewritten from old agents (build/plan/coder/local) to current set (coder/architect/monitor/home/google/reviewer/researcher/cml). Replaced outdated `prompt_async` HTTP API references with current TUI `appendPrompt`+`submitPrompt` mechanism.
- **(M1) Ask queue safety** — `_ask_queue.remove()` in `bridge.py` now uses `contextlib.suppress(ValueError)` to prevent crash if pending item was already removed by another coroutine.
- **(M2) `_optional_int` input validation** — `_optional_int()` now raises `ValueError` with a descriptive message for non-integer values. All 4 call sites (replace_todos, add_todo, update_todo, remove_todo) catch the error and return a proper `{"error": ...}` response instead of causing an unhandled exception.
- **(M3) Message size limit** — new `MAX_MESSAGE_SIZE` (1 MB) enforced on relay, broadcast, and delegate commands in both socket and MCP paths. Prevents memory/performance issues from oversized messages.

## [0.9.11] - 2026-03-22

Code review follow-up — high-priority security findings (H2, H3).

### Added
- **(H2) MCP bearer token authentication** — MCP HTTP server now requires `Authorization: Bearer <token>` header when `socket_token` is configured. Uses constant-time comparison (`hmac.compare_digest`). Unauthenticated requests receive 401 Unauthorized. Plugin reads token from `~/.config/claude-xmpp-bridge/socket_token` or `CLAUDE_XMPP_SOCKET_TOKEN` env var and includes it in all MCP fetch requests.
- **(H3) MCP session ownership validation** — tools that operate on a specific session (`receive_messages`, `replace_todos`, `add_todo`, `update_todo`, `remove_todo`, `list_todos`, `get_session_context`, `acquire_file_lock`, `release_file_lock`, `reply_to_last_sender`) now verify that the calling MCP client is bound to the target session. Prevents agent A from draining agent B's inbox or manipulating agent B's todos/locks.

## [0.9.10] - 2026-03-22

Code review follow-up — high-priority bug fixes (H1, H4, H6).

### Fixed
- **(H1) Tmux pane ID support** — `_TARGET_RE` regex in `multiplexer.py` now includes `%` character, fixing delivery to tmux pane targets like `%3`. Previously all tmux deliveries would fail with "Rejected invalid tmux target".
- **(H4) Task state transition validation** — `task_update_status` in `registry.py` now enforces valid state transitions (pending→accepted/completed/failed/cancelled, accepted→completed/failed/cancelled). Terminal states (completed, failed, cancelled) reject further changes. Raises `ValueError` on invalid transitions; both socket and MCP call sites handle the error gracefully.
- **(H6) MCP client session pruning** — `_client_sessions` dict in `mcp_server.py` is now pruned during stale session cleanup via `prune_stale_client_sessions()`, preventing unbounded memory growth in long-running bridge processes.

## [0.9.9] - 2026-03-22

### Fixed
- **Switch from promptAsync to TUI injection** — `promptAsync` processes messages in background but TUI stays on empty "new session" screen (user sees nothing). Now uses `appendPrompt` + `submitPrompt` which is the same path as user typing — TUI stays in sync, messages appear in conversation. 50ms delay between append and submit to handle TUI's internal `setTimeout(..., 0)` layout update.

## [0.9.8] - 2026-03-22

### Fixed
- **Fix SDK v1 parameter format for promptAsync** — plugin receives v1 SDK (`@opencode-ai/sdk`) which requires `{ path: { id }, body: { parts } }` format, not v2 flat `{ sessionID, parts }`. Previous format caused URL to remain `/session/{id}/prompt_async` with literal `{id}` and empty body. Removed broken TUI fallback strategy (race condition with `appendPrompt` + `submitPrompt`).

## [0.9.6] - 2026-03-22

### Fixed
- **Dual injection strategy** — try SDK `promptAsync` first, fall back to TUI `appendPrompt` + `submitPrompt` if unavailable or failing. TUI approach simulates user input and works reliably in all modes.

## [0.9.5] - 2026-03-22

### Fixed
- **Add SDK method availability check and detailed logging** — check if `client.session.promptAsync` exists before calling, log SDK response details (status, error, data) for debugging.

## [0.9.4] - 2026-03-22

### Fixed
- **Use SDK client instead of HTTP fetch for prompt_async** — OpenCode TUI mode does not start an HTTP server on any port. The plugin SDK client uses internal Hono router fetch, which works without a network server. Replaced direct `fetch()` with `client.session.promptAsync()`.

## [0.9.3] - 2026-03-22

### Fixed
- **Fix double-slash in prompt_async URL** — `URL.href` returns `http://localhost:4096/` with trailing slash, causing `//session/...` path. Strip trailing slash from resolved server URL.

## [0.9.2] - 2026-03-22

### Fixed
- **Fix prompt_async URL resolution** — `input.serverUrl` is a URL object getter, not a string. Read it lazily at call time (not at plugin init) and convert via `.href`. Fallback to `OPENCODE_SERVER_URL` env or `http://localhost:4096`.

## [0.9.1] - 2026-03-22

### Fixed
- **Fallback polling for idle agents** — added 5s fallback polling timer (`XMPP_BRIDGE_IDLE_POLL_MS`) to ensure message delivery when agent is parked on empty prompt. CR nudge is a no-op in OpenCode TUI raw terminal mode, and `session.idle` does not re-fire for already-idle agents. The fallback timer calls `pollInbox()` every 5s while `isIdle` is true.

## [0.9.0] - 2026-03-22

### Changed
- **Push-based message delivery** — replaced rawRelay (screen stuff) with OpenCode HTTP API (`prompt_async`). Messages injected via `POST /session/{id}/prompt_async` instead of screen stuff relay. Eliminates 1.5s idle delay, messageBuffer (1-per-cycle limit), and GNU Screen dependency. All pending messages concatenated into single prompt on `session.idle`. Fallback polling (5s default, configurable via `XMPP_BRIDGE_IDLE_POLL_MS`) ensures delivery to idle agents on empty prompt where CR nudge is a no-op.

### Removed
- `rawRelay()` function (screen stuff via claude-xmpp-client relay)
- `messageBuffer` local queue (1 message per poll cycle)
- 1.5s delay before inbox poll on session.idle
- `!STY` guard on pollInbox (prompt_async works without Screen)

## [0.8.26] - 2026-03-21

### Changed
- **Always-nudge for inter-agent communication** — relay, broadcast, and reply_to_last now always use inbox+nudge (`_nudge_session`) instead of screen inject (`_stuff_to_session`) for inter-agent message delivery. Screen inject is preserved only for human→agent sends (XMPP `send` without `sender_session_id`). This eliminates the race condition where screen inject could paste text into an agent mid-task. The asking guard remains as a safety net for human→agent screen injects.

### Fixed
- **Test suite updated for always-nudge behaviour** — 20 tests in `test_bridge.py` and `test_mcp_server.py` updated to assert `_nudge_session` calls instead of `_stuff_to_session` for inter-agent paths, verify nudge-based inbox enqueue, and check correct XMPP notification mode.

## [0.8.25] - 2026-03-21

### Fixed
- **OpenCode plugin: report `asking` state to bridge** — plugin now calls `reportState("asking")` on `permission.asked` event and `reportState("running")` on `permission.replied`. This enables the asking guard (added in v0.8.24) to actually detect when an agent is waiting for a permission prompt and fall back to inbox delivery instead of screen inject.

## [0.8.24] - 2026-03-21

### Added
- **Asking guard for inter-agent screen inject** — when a target agent is in `asking` or `waiting_for_permission` state, `_stuff_to_session()` with `asking_guard=True` falls back to inbox enqueue + CR nudge instead of screen inject, preventing garbage text from being pasted into the permission prompt. All inter-agent communication paths (socket relay, broadcast, reply_to_last, MCP send_message, MCP broadcast) now use this guard.

## [0.8.23] - 2026-03-21

### Added
- **OpenCode plugin: CML agent icon** — added 🧠 (brain) icon for the `cml` agent (Centrální Mozek Lidstva orchestrator) to the agent icon mapping, header comments, and env variable documentation.

## [0.8.22] - 2026-03-21

### Changed
- **OpenCode plugin: update agent icons to match current agent setup** — replaced obsolete agent icons (build/plan/local) with current agents (coder 🟢, architect 🔴, monitor 🟠, home 🩵, google 🔵, reviewer 🟡, researcher ⚪) matching their TUI color configuration.

## [0.8.21] - 2026-03-16

### Added
- **OpenCode plugin detects question parts in assistant messages** — when the agent asks a question (interactive question tool), the screen window title switches to 🔴 (interaction) instead of 🟢 (idle), making it immediately visible that the agent is waiting for user input. The bridge state is also reported as `interaction`.

## [0.8.20] - 2026-03-13

### Changed
- **OpenCode plugin caches the MCP `mcp-session-id` between inbox polls** — `pollInbox()` now reuses the current MCP streamable-HTTP session and only falls back to `initialize` after bridge unavailability or MCP request failure, cutting the steady-state poll overhead from two HTTP requests to one.
- **Structured JSON envelope proposal is now considered complete** — `NOTES.md` marks the old protocol proposal as implemented in practice via bridge-generated JSON envelopes and structured `receive_messages` metadata.

## [0.8.19] - 2026-03-13

### Changed
- **`send_notification()` and `send_and_wait()` accept `connection_timeout` and
  `disconnect_grace` keyword arguments** — defaults unchanged (30s / 1s), but tests
  now pass `connection_timeout=0.1, disconnect_grace=0` to avoid the 30-second real
  waits that made the test suite appear to hang.
- Test suite completes in ~18s instead of 40s+.

## [0.8.18] - 2026-03-13

### Added
- **Task delegation pattern** — Full inter-agent task delegation with DB tracking:
  new MCP tools `delegate_task`, `report_task_result`, `list_delegated_tasks`;
  socket commands `delegate`, `task_result`, `list_tasks`;
  CLI commands `delegate`, `task-result`, `list-tasks`.
  Tasks flow through states `pending` → `accepted` → `completed`/`failed` (or `cancelled`),
  with XMPP JSON notifications for human observer and audit logging.

### Changed
- **`receive_messages` now returns `list[dict]` instead of `list[str]`** (BREAKING) —
  Each message is a dict with keys: `text`, `source_type` (`agent`/`system`/`human`/`null`),
  `from_session`, `message_id`, `ts`, `type`. The envelope from bridge-generated
  messages is automatically stripped; agents get clean text plus structured metadata.
  Implements NOTES #6.

## [0.8.17] - 2026-03-13

### Fixed
- **`idle_seconds` no longer grows while a session is actively running** —
  `get_context`, `list`, and MCP session listing now report `idle_seconds = 0`
  unless the session state is actually `idle`, so live coordination views stop
  misreporting busy agents as "idle for N seconds".

## [0.8.16] - 2026-03-12

### Fixed
- **OpenCode plugin no longer reports active sessions as idle during tool runs** —
  `tool.execute.before` now clears the internal `isIdle` flag before sending
  `state=running`, so periodic heartbeats and `get_context` stay consistent while
  the agent is actively working.

### Changed
- **Setup wizard now protects user-managed custom symlinks on fresh installs** —
  hooks, OpenCode plugin, sandbox targets, bash completion, and systemd unit now
  prompt before replacing any existing non-canonical symlink, not just plain files.

## [0.8.15] - 2026-03-12

### Changed
- **All setup wizard installations now use symlinks instead of copies** — hooks
  (`~/.claude/hooks/`), sandbox script (`~/.local/bin/sandbox`), bash completion,
  and systemd unit are installed as symlinks pointing to the canonical sources, so
  `pipx upgrade` automatically propagates updates without requiring a manual
  `setup -u` step.
- **New `_install_symlink()` helper** consolidates symlink creation, replacement of
  plain files, and stale/dangling symlink handling into a single reusable function.
- **Uninstall functions now handle both symlinks and plain files** — `_uninstall_hooks`,
  `_uninstall_sandbox`, and `_uninstall_bridge` correctly detect and remove symlinks
  in addition to regular files.

## [0.8.14] - 2026-03-12

### Changed
- **OpenCode plugin is now installed as a symlink instead of a copy** — the setup
  wizard creates a symlink from `~/.config/opencode/plugins/xmpp-bridge.js` to the
  canonical plugin source (editable install or pipx shared data), so `pipx upgrade`
  automatically propagates plugin updates without requiring a manual `setup -u` step.
- **Removed `_render_opencode_plugin()` source patching** — title-only mode is now
  configured purely via the `XMPP_BRIDGE_MODE=title-only` environment variable
  instead of patching the JS source at install time, which was the last barrier to
  symlink-based installation.
- **Existing plain-file plugin copies are replaced with symlinks on upgrade** — running
  `claude-xmpp-bridge-setup` or `setup -u` detects stale plain-file copies and
  replaces them with the correct symlink.
- **Legacy plugin copies are removed** — the old data-dir copy at
  `~/.local/share/claude-xmpp-bridge/opencode/plugins/xmpp-bridge.js` is cleaned up
  during install/upgrade instead of being synced.

## [0.8.6] - 2026-03-12

### Fixed
- **MCP tools now remember the caller's bridge session automatically** — after an
  MCP client calls a session-scoped tool such as `receive_messages(session_id)`,
  later `send_message(...)`, `broadcast_message(...)`, and
  `reply_to_last_sender(...)` calls from the same MCP client can reuse that
  session identity even if `sender_session_id` is omitted, preventing remaining
  `from: null` relay envelopes in OpenCode agent conversations.

## [0.8.7] - 2026-03-12

### Fixed
- **MCP sender fallback now tracks streamable-HTTP session identity too** — the
  bridge now reuses the caller's prior bridge `session_id` by stable
  `mcp-session-id` request headers in addition to FastMCP `client_id`, covering
  OpenCode tool-call paths where `client_id` alone is missing or unstable and
  preventing remaining `from: null` relays.

### Changed
- **Added MCP identity-miss audit records for runtime diagnosis** — when an MCP
  send/broadcast still arrives without any recoverable sender identity, the
  bridge now logs structured request metadata to help pinpoint the remaining
  caller path instead of failing silently.

## [0.8.8] - 2026-03-12

### Fixed
- **OpenCode MCP callers now bind to bridge sessions during discovery traffic** —
  the bridge now watches the first `list_tools` / `list_prompts` /
  `list_resources` requests that arrive right after OpenCode session
  registration and binds that MCP caller identity to the freshly registered
  bridge session, so later `send_message(...)` calls from the same transport no
  longer fall back to `from: null` when no explicit `sender_session_id` was
  passed.

## [0.8.9] - 2026-03-12

### Fixed
- **Bridge-native relay/broadcast replies now always include `message_id`** —
  socket relay, broadcast, and reply-to-last-sender paths now generate and
  propagate short `message_id` values in both the generated terminal envelope
  and the observer-facing XMPP JSON payload, eliminating remaining
  `message_id: null` relay metadata.

## [0.8.10] - 2026-03-12

### Fixed
- **OpenCode plugin now routes caught handler exceptions into structured plugin logs** —
  startup tasks, event handling, and tool hooks now catch unexpected plugin
  errors and report them via `client.app.log(...)` instead of letting raw
  diagnostics leak to terminal stdout/stderr.

## [0.8.11] - 2026-03-12

### Fixed
- **OpenCode plugin now keeps bridge CLI stderr out of the terminal UI** —
  `claude-xmpp-client` calls now run through quiet spawned subprocesses with
  captured stdout/stderr, so expected bridge errors such as `bridge not running`
  are handled internally and logged through OpenCode instead of being printed
  directly into the TUI.

## [0.8.12] - 2026-03-12

### Fixed
- **OpenCode plugin now quiets helper script failures too** — optional helper
  commands such as `~/claude-home/agent-notify.sh` now run through the same
  quiet spawned subprocess path as bridge client calls, so missing helpers no
  longer leak Bun `command not found` messages into the OpenCode terminal UI.

## [0.8.13] - 2026-03-12

### Fixed
- **OpenCode plugin now skips unavailable helper scripts entirely** — optional
  helper commands such as `~/claude-home/agent-notify.sh` are now checked for
  executability up front and are not spawned at all when absent, removing both
  unnecessary work and the remaining chance of helper-related terminal noise.

## [0.8.5] - 2026-03-11

### Fixed
- **CLI relay/broadcast now inherit `BRIDGE_SESSION_ID` by default** — local
  `claude-xmpp-client relay` and `broadcast` commands now fall back to the
  caller's environment-provided session ID when `--session-id` is omitted,
  preventing agent-originated bridge messages from losing sender identity and
  falling back to `from: null`.

## [0.8.4] - 2026-03-11

### Fixed
- **Reply-to-sender now survives inbox-only MCP delivery paths** — agent-originated
  relay messages now preserve `from_session` even when delivered through MCP inbox
  queuing, so direct agent replies no longer fall back to the human observer in
  those paths.

## [0.8.3] - 2026-03-11

### Added
- **Release guard for plugin-only changes** — test coverage now fails if the
  OpenCode plugin changes relative to `HEAD` without also changing the package
  version, preventing future `pipx upgrade` misses when only plugin assets were
  updated.

## [0.8.2] - 2026-03-11

### Fixed
- **OpenCode plugin shutdown no longer waits on bridge/helper cleanup** — end
  notification, bridge unregister, and Screen dynamictitle restore are now sent
  as best-effort background cleanup instead of blocking `server.instance.disposed`,
  reducing slow plugin shutdowns.

## [0.8.1] - 2026-03-11

### Fixed
- **OpenCode plugin shutdown no longer forces a title reset escape sequence** —
  the dispose path now clears timers and restores Screen dynamictitle without
  explicitly writing a title reset during shutdown, avoiding terminal garbage in
  some Screen/OpenCode exit flows.

## [0.8.0] - 2026-03-11

### Changed
- **Setup wizard now auto-configures OpenCode title-only mode** — when the user
  installs the OpenCode plugin without selecting `bridge-daemon`, the wizard now
  writes the plugin with `title-only` as the default bridge mode instead of
  requiring a manual environment override later.
- **OpenCode plugin now reports diagnostics through structured plugin logs** —
  bridge/plugin warnings and errors go through `client.app.log(...)` with
  `info`/`warn`/`error` levels and throttling instead of contributing raw noise
  to the terminal UI.

## [0.7.49] - 2026-03-11

### Added
- **Title-only OpenCode plugin mode** — set `XMPP_BRIDGE_MODE=title-only` to keep
  Screen/tmux title indicators while disabling all bridge/MCP traffic.
- **Auto-disable when bridge is missing** — set
  `XMPP_BRIDGE_DISABLE_WHEN_MISSING=1` to let the plugin switch permanently into
  title-only mode when startup bridge calls fail.

## [0.7.48] - 2026-03-11

### Changed
- **OpenCode plugin now degrades quietly without a bridge** — when the local
  bridge/MCP server is unavailable, the plugin stops fast polling/re-register
  loops, suppresses repeated failed bridge calls during idle events, skips helper
  scripts until registration succeeds, and retries recovery in the background on
  a slower timer.

## [0.7.47] - 2026-03-11

### Changed
- **Session overview now exposes liveness and reply telemetry** — `list`,
  `list_sessions`, and `get_session_context` now include `last_seen`,
  derived `idle_seconds`, and `last_agent_sender`, making it easier to spot
  idle/stuck agents and see the current reply target without an extra lookup.

## [0.7.46] - 2026-03-11

### Added
- **Socket/CLI parity for reply-to-sender flow** — local bridge clients can now
  use `reply_to_last_sender` via the socket API and `claude-xmpp-client reply-last`
  instead of relying on MCP-only access for direct agent replies.

## [0.7.44] - 2026-03-11

### Changed
- **MCP relay metadata can now identify the sender** — `send_message` accepts
  optional `sender_session_id`, and generated relay payloads now propagate it in
  the JSON `from` field so receiving agents can reply directly to the originating
  session instead of responding to the human observer.

## [0.7.45] - 2026-03-11

### Added
- **Reply to the last agent sender via MCP** — the bridge now remembers the last
  non-null relay sender seen by `receive_messages(session_id)` and exposes
  `reply_to_last_sender(session_id, message, nudge=True)` so agents can answer
  other agents directly without manually parsing relay metadata.

### Changed
- **Session context now includes `last_agent_sender`** — MCP context payloads can
  expose the currently remembered reply target for the session.

### Documentation
- Documented the recommended reply flow using `BRIDGE_SESSION_ID` as
  `sender_session_id` when agents call MCP `send_message`.

## [0.7.43] - 2026-03-10

### Added
- **Bridge-native MCP todo/context API** — MCP now exposes `get_session_context`,
  `list_todos`, `replace_todos`, `add_todo`, `update_todo`, and `remove_todo`.
  Session context includes todos, bridge-native file locks, `todo_count`,
  `lock_count`, `inbox_count`, and `todos_version` so agents can coordinate
  through MCP without shell-side helpers.

### Changed
- **OpenCode plugin reports a build-aware ref** — plugin registration now sends
  `plugin_version` as `semver+hash`, where the hash is derived from the plugin's
  own source file. This means local plugin-only changes remain visible in `/list`
  even when the Python package version did not change.
- **`/list` shows compact plugin build refs** — when a plugin reports
  `0.7.43+abc1234`, the human-facing session list displays `@abc1234` instead of
  the full semantic version string.
- **Bridge shutdown notification includes version** — XMPP stop messages now show
  the bridge version that was running, matching the startup notification.
- **Todo writes now use optimistic locking** — `replace_todos` supports
  `expected_version`, and todo mutations increment `todos_version` to prevent
  silent last-write-wins overwrites.

### Fixed
- **Bridge-native file locks are safer** — lock acquisition is now atomic,
  cleanup of stale locks respects project filtering, and filepaths are normalized
  before lock identity checks so equivalent paths cannot create duplicate locks.

### Tests
- Added coverage for MCP todo/context APIs, optimistic todo version conflicts,
  atomic todo item operations, build-aware plugin refs, and lock regression cases
  (atomic acquire, project-filtered cleanup, normalized paths).

## [0.7.42] - 2026-03-10

### Added
- **Bridge-native MCP file locks** — the bridge now stores file locks in SQLite
  and exposes them via MCP: `acquire_file_lock`, `release_file_lock`,
  `list_file_locks`, and `cleanup_stale_locks`. This is the first major step
  toward MCP-only multi-agent coordination without shell-side lock helpers.

### Changed
- **`list_file_locks` / `cleanup_stale_locks` merge native and legacy locks** —
  MCP now returns both bridge-native locks (`source: "bridge"`) and legacy
  lock-hint files from `~/.claude/working` (`source: "legacy"`), so agents can
  migrate gradually while still seeing the full coordination picture.
- **Inter-agent terminal injections are explicitly marked as generated** —
  relay/broadcast deliveries are wrapped in a `[bridge-generated message]` block
  with a JSON metadata line, making it obvious in shared Screen/tmux windows
  that the text came from the bridge and not a human.
- **OpenCode plugin reduces no-bridge noise** — when the bridge/MCP server is
  down, the plugin enters a retry cooldown (`XMPP_BRIDGE_RETRY_MS`) and stops
  hammering bridge calls on every idle/state event, which reduces expected error
  spam in logs/SIEM.

### Fixed
- **Screen integration stabilised further** — title updates are debounced,
  startup title work is deferred, `tool.execute.before` no longer triggers
  Screen redraws, and per-window `hstatus` cleanup avoids prompt garbage in
  hardstatus/caption without corrupting the terminal.
- **Generated relay messages no longer double-wrap** — nudge/inbox delivery
  paths detect an already wrapped bridge-generated payload and leave it intact.

### Tests
- Added and extended coverage for generated-message formatting, Screen title
  behavior, no-bridge plugin cooldown, native file lock registry, and MCP file
  lock tools.

## [0.7.41] - 2026-03-10

### Fixed
- **Screen/OpenCode redraw artefacts — stop updating Screen title from `tool.execute.before`**.
  The previous implementation still called `screen -X title` from very frequent
  runtime events while OpenCode TUI was actively rendering, which could collide
  with GNU Screen caption/hardstatus redraws in some setups and produce repeated
  status lines, flicker, and window-list garbage.

  The plugin now:
  - removes title updates from `tool.execute.before` entirely (it still reports
    `running` state to the bridge)
  - debounces all title writes via a scheduler (`XMPP_BRIDGE_TITLE_DEBOUNCE_MS`,
    default 750 ms)
  - defers startup title setup via `setImmediate()` so it does not run during
    the most fragile part of OpenCode TUI initialisation
  - keeps title changes only on coarse state transitions (`startup`,
    `session.created`, `session.status`, `session.idle`, `permission.*`)
  - clears pending title timers during shutdown cleanup

### Added
- **Plugin redraw-safety tests** — structural tests now verify that title updates
  are scheduled/debounced, that `tool.execute.before` no longer changes the
  title, and that shutdown clears pending title timers.
- **Screen title integration smoke test** — new integration coverage exercises
  real `screen -X title`, `screen -X dynamictitle`, and `screen -Q title`
  against an isolated Screen session with aggressive `caption`/`hardstatus` /
  `backtick` settings.

## [0.7.40] - 2026-03-10

### Fixed
- **Root cause of Screen TUI artefacts identified and fixed** — OpenCode TUI
  sends `\033]0;OpenCode\007` (OSC 0 window title escape) on every redraw.
  Screen intercepts this from the pty and updates the window title, which
  triggers a caption/hardstatus redraw.  Combined with `backtick` intervals
  in `.screenrc` this caused constant caption redraws colliding with OpenCode's
  own rendering → doubled window lists, flickering, garbage characters.

  **Fix:** plugin now runs `screen -X dynamictitle off` at startup (outside
  sandbox).  This tells Screen to ignore title escape sequences from the pty
  of that window — OpenCode's OSC 0 writes are silently discarded.  The plugin
  retains full control of the window title via `screen -X title` (socket IPC,
  no pty involvement).  `dynamictitle on` is restored on `server.instance.disposed`.

## [0.7.39] - 2026-03-10

### Fixed
- **Screen hardstatus artefacts (race condition with backtick redraws)** —
  `setTitle()` was calling `screen -X title` on every state change event
  (`tool.execute.before`, `session.status`, `session.idle`, `message.updated`).
  With `backtick 2 1 1 uptime` in `.screenrc` (1-second hardstatus redraw),
  concurrent `screen -X title` calls collided with Screen's internal redraw,
  producing doubled window lists, flickering, and garbage in the statusbar.

  **Fix:** added a `lastTitle` cache — `setTitle()` now skips `screen -X title`
  (and stdout/OSC writes) when the title string has not changed since the last
  call.  The title only changes on actual state transitions (idle→running,
  running→idle, agent switch, permission dialog), so the number of `screen -X`
  calls drops from O(tool calls) to O(state changes).

## [0.7.38] - 2026-03-10

### Fixed
- **`detectSandbox()` no longer calls `screen -Q`** — the previous implementation
  ran `screen -S $STY -Q title` to probe socket availability, but `screen -Q`
  writes "session not found" errors to stderr which leaked into the OpenCode TUI
  as visible error lines.  Detection is now done by checking whether the Screen
  socket file exists on the filesystem (`fs.existsSync($SCREENDIR/$STY)`), which
  is silent, synchronous, and has no side effects.  `detectSandbox` is also now
  a plain (non-async) function since no subprocess is needed.

## [0.7.37] - 2026-03-10

### Fixed
- **Screen TUI artefacts on startup** — the plugin's `setTitle()` was falling back
  to writing raw `ESC k ... ESC \` escape sequences directly to stdout whenever
  `screen -X title` failed (including transient failures at startup due to a race
  condition before the Screen socket is ready).  Writing escape sequences to the
  inherited pty while OpenCode TUI is active causes Screen to redraw `caption` /
  `hardstatus` at the wrong moment, producing doubled window lists, flickering,
  and garbage characters (especially visible with `altscreen on` + `caption always`
  in `.screenrc`).

  **Fix:** sandbox is now detected **once at startup** via `screen -S $STY -Q title`.
  The stdout escape fallback is used **only** when `inSandbox === true` (bwrap
  `--new-session` → no socket access).  Outside sandbox, `screen -X title` is
  always used; transient failures are silently ignored (next `setTitle()` call
  will succeed).

- **`session-start-title.sh` hook** — same issue: the hook was unconditionally
  writing `\033k...\033\\` to stderr (the inherited Screen pty).  Now tries
  `screen -S $STY -p $WINDOW -X title` first; falls back to escape sequences
  only when the socket is unavailable (sandbox / no Screen).

## [0.7.36] - 2026-03-10

### Fixed
- **`send()` uses `self.is_connected` internally** — the method was still calling
  `self.connected.is_set()` directly instead of the new `is_connected` property,
  creating an inconsistency in the class's own API.
- **`TestBackoffEscalation` now tests real logic** — the test previously manually
  incremented `_backoff` (duplicating constants, not testing code).  It now calls
  `_on_disconnected()` directly so any change to the backoff formula is caught.

### Changed
- **`_on_disconnected` docstring extended** — documents the `_should_reconnect=False`
  branch that skips reconnect scheduling.

## [0.7.35] - 2026-03-10

### Added
- **`XMPPConnection.is_connected` property** — convenience property that mirrors
  `conn.connected.is_set()` so callers no longer need to access the internal
  asyncio `Event` directly.
- **Additional `test_xmpp.py` coverage** — new test classes cover `is_connected`,
  `_on_message` callback dispatch (including no-callback and replacement cases),
  `send()` HTML stripping (`del msg["html"]`), and `start()` event-handler
  registration / force-STARTTLS path.

### Changed
- **`XMPPConnection` private methods gain docstrings** — `_on_session_start`,
  `_on_message`, and `_on_disconnected` now have concise docstrings describing
  their purpose and side-effects.

## [0.7.34] - 2026-03-10

### Changed
- **`email_threshold` default raised from 500 to 4000** — the previous 500-char
  threshold was too aggressive, causing routine messages (e.g. 532 chars) to be
  truncated on XMPP with "full message sent by email" even though XMPP handles
  multi-KB messages fine.  The new 4000-char default keeps XMPP messages intact
  for typical usage and only triggers email relay for genuinely large payloads
  (full file contents, long diffs, etc.).  Configurable via `email_threshold`
  in config.toml or `CLAUDE_XMPP_EMAIL_THRESHOLD` env var.

## [0.7.33] - 2026-03-10

### Added
- **`XMPP_OUT` audit event** — every outgoing XMPP message is now recorded
  in the structured audit log with `recipient`, `body_len`, `original_len`,
  `email_relay` (bool), and `ok` fields.  Previously there was no visibility
  into what the bridge actually sent.
- **INFO-level log when email relay triggers** — `_xmpp_send` now logs the
  message length, threshold, and SMTP target so email relay activation is
  visible in production logs (`journalctl`).

### Changed
- **`email_notify.py` success log promoted from DEBUG to INFO** — previously
  `"Email sent to …"` was only visible at DEBUG level, making it impossible
  to confirm delivery in production.

### Fixed
- **Stale test mocks** — three email-relay tests (`test_short_message_no_email`,
  `test_no_email_when_smtp_host_empty`, `test_exactly_threshold_length_no_email`)
  were mocking `asyncio.ensure_future` but the code has used `asyncio.create_task`
  since v0.7.31.  The assertions were silently passing without testing anything.
  Now correctly mock `asyncio.create_task`.

## [0.7.32] - 2026-03-10

### Changed
- **Refactor: `multiplexer.py` extracted `_run_cmd` helper** — eliminated 6×
  duplicated subprocess + timeout + error-handling boilerplate.  Added named
  constants `_CMD_TIMEOUT` (5 s) and `_INTER_CMD_DELAY` (50 ms).
- **Refactor: `socket_server.py` switched from `reader.read()` to
  `reader.readline()`** — line-based protocol now correctly reads exactly one
  JSON request per connection instead of waiting for EOF.  Added explicit size
  guard (64 KB max).
- **Refactor: `bridge.py` `_ask_queue` changed from `list` to
  `collections.deque`** — `popleft()` O(1) for the common case; `remove()`
  fallback only for mid-queue timeouts.
- **Refactor: `messages.py` removed `object.__setattr__` hack** — frozen
  dataclass overrides now use constructor kwargs via `Messages(**overrides)`.
- **Refactor: `bridge.py` extracted `_sorted_ids` helper** — deduplicated
  session sort logic from 3 call sites.
- **`__init__.py` added `__all__`** for explicit public API.
- **`audit.py` creates parent directory** for file-based audit log target if
  it does not exist (prevents `FileNotFoundError`).
- **`config.py` `_toml_str` logs warning** on non-string TOML values instead
  of silently coercing them.

## [0.7.31] - 2026-03-10

### Fixed
- **CRITICAL: `_TARGET_RE` accepted empty target strings** — regex quantifier
  changed from `{0,128}` to `{1,128}` in `multiplexer.py`.
- **CRITICAL: `_check_permissions` silently passed on `OSError`** — now logs a
  warning instead of silently ignoring permission-check failures.
- **CRITICAL: `force_starttls = bool(val)` evaluated `"no"` as `True`** — added
  proper string-to-bool parsing in `config.py`.
- **`asyncio.ensure_future` fire-and-forget lost errors** — replaced with
  `asyncio.create_task` + `_email_task_done` callback in `bridge.py`.
- **Client recv loop had no size limit** — added 1 MB cap in `client.py`.
- **tmux liveness check missing `OSError` handling** — added in `bridge.py`.
- **`config.py` `int()` env var parsing lacked error handling** — added
  `ValueError` → `SystemExit` with `from None` for `SMTP_PORT` and
  `EMAIL_THRESHOLD`.
- **Registry error message said "colons" but regex excluded them** — fixed
  error text in `registry.py`.
- **`email_notify.py` had broad `except Exception`** — narrowed to
  `SMTPException`, `OSError`, `TimeoutError`.
- **`socket_server.py` had broad `except Exception`** — split
  `UnicodeDecodeError` + `log.exception` for unexpected errors.
- **Redundant `import json as _json` in `cli.py`** — removed.
- **`_source_icon` created merged dict on every call** — icons dict now cached
  in `XMPPBridge.__init__`.
- **tmux pane IDs (`%3`) rejected by `STY_RE`** — added `%` to allowed
  characters.

### Changed
- `_short_path` in `mcp_server.py` now delegates to `bridge._short_path` when
  bridge is available, eliminating code duplication.

## [0.7.30] - 2026-03-10

### Changed
- **JSON inter-agent XMPP notifications:** Relay and broadcast XMPP observer
  messages now use structured JSON instead of plain-text emoji format.  This
  makes inter-agent traffic machine-parseable for LLMs and auditable for humans.
  Format: `{"type": "relay"|"broadcast", "mode": "nudge"|"screen"|"inbox",
  "from": "...", "to": "...", "message": "...", "ts": 1741612800.123}`.
  MCP server messages also include a `"message_id"` field.
- Message bodies are no longer truncated in XMPP notifications (full text is
  included in the JSON payload).

## [0.7.29] - 2026-03-10

### Fixed
- **`bridge.py` `_screen_query_locks` memory leak:** Per-STY `asyncio.Lock`
  instances used to serialize `screen -Q` queries were never cleaned up when
  sessions were removed.  `_cleanup_stale_sessions` now prunes locks for STY
  values that no longer have any registered session.

### Removed
- Dead code `_ALIVE_CHECK_CMDS` dict (unused since v0.7.26 when `_is_session_alive`
  was rewritten to use socket-file checks and `_screen_window_alive`).

## [0.7.28] - 2026-03-10

### Fixed
- **`bridge.py` `_screen_window_alive`:** Serialize `screen -S <sty> -Q title`
  calls per STY using `asyncio.Lock`.  GNU Screen's `-Q` flag creates a
  temporary `-queryA` socket; concurrent `-Q` calls on the same session collide
  and return exit 1 with "There is already a screen running", causing the bridge
  to incorrectly mark live sessions as dead.  This was the root cause of alloy
  (and other) sessions being repeatedly cleaned up and re-registered every
  cleanup cycle.

## [0.7.27] - 2026-03-10

### Added
- **`registry.py`:** `SessionInfo` now includes a `last_seen` field (Unix timestamp).
  The field is persisted in a new `last_seen REAL` column (auto-migrated on startup)
  and updated on every `state` command from the plugin (heartbeat).
- **`bridge.py` `_screen_window_alive(sty, window)`:** New async helper that runs
  `screen -S <sty> -p <window> -Q title` to check whether a specific screen window
  still exists.  Returns `True` on timeout/OSError to avoid false-positive dead
  detection.
- **`bridge.py` `_is_session_alive` (screen backend):** Now performs a three-stage
  liveness check: (1) socket-file existence (fast, no subprocess), (2) window-level
  subprocess check via `_screen_window_alive`, (3) heartbeat TTL check — if
  `last_seen` is set and older than `HEARTBEAT_TTL` (300 s ≈ 5 min, ~3 missed
  heartbeats), the session is considered dead.  This eliminates stale DB sessions
  that survive bridge restarts when opencode has already exited but the screen
  window/socket remain.

### Fixed
- Stale sessions (opencode exited, bash still running in screen window) no longer
  appear in `/list` after a bridge restart.  Previously they would persist
  indefinitely because the socket and window checks both returned alive.

## [0.7.26] - 2026-03-10

### Fixed
- **`_is_session_alive` (screen backend):** Replaced `screen -Q title` subprocess
  with a direct socket-file existence check (`~/.screen/<sty>`).  The subprocess
  approach silently failed from a TTY-less process (systemd user service): screen
  reported attached sessions as dead, causing the bridge to delete live sessions
  every 60 s and spam `Error: session not found` in Claude windows.  The socket
  file is accessible without a controlling terminal from any process of the same
  user.  New helper methods `_screen_socket_path(sty)` and `_screen_socket_alive(sty)`
  implement the check; all affected tests were updated to mock `_screen_socket_alive`
  instead of `asyncio.create_subprocess_exec`.

## [0.7.25] - 2026-03-10

### Fixed
- **JS plugin:** `session.deleted` handler now resets `registeredSessionID` to
  `null` and clears `reregTimer` when the deleted session matches the currently
  registered one.  Previously the timer kept firing `reportState` for the
  deleted session, which triggered `reregisterIfNeeded` and re-registered the
  session immediately after deletion — an infinite re-register loop.
- **bridge.py `_is_session_alive`:** Added `slot` variable for debug logging
  and improved log message to include the slot identifier (sty:window) when a
  session is detected as dead.

## [0.7.24] - 2026-03-09

### Added
- `tests/test_plugin_sandbox.py` — 13 static invariant tests for the OpenCode
  plugin's sandbox-safe behaviour: `CLIENT_BIN` null fallback (runClient and
  rawRelay return `{exitCode:127}` silently), `setTitle` stdout escape-sequence
  fallback (`\x1bk`), `screenTitleWorks` cache, `.nothrow()` on every bun
  shell `$\`...\`` call, and `registeredSessionID` guards in `pollInbox`,
  `reregTimer` callback, and `reportState`.
- `TestClientSubcommandsWithoutBridge` in `test_client_integration.py` — 3
  integration tests verifying exit codes when bridge is not running: `state`
  exits non-zero with `Error:` in stderr; `register` and `unregister` exit 0
  silently (plugin fire-and-forget contract).

## [0.7.23] - 2026-03-09

### Added
- New integration test file `tests/test_client_integration.py` with 10 tests
  covering the full `claude-xmpp-client` ↔ bridge socket protocol: exit codes
  for `state` (unknown session, known session, bridge not running), agent mode
  updates, and the complete re-registration flow after a simulated bridge
  restart.  Tests use `asyncio.run_in_executor` so the subprocess doesn't
  block the in-process socket server.
- `pytest.mark.integration` marker for subprocess-based tests; run only unit
  tests with `pytest -m "not integration"`.
- Plugin: `REREG_INTERVAL_MS` is now configurable via
  `XMPP_BRIDGE_REREG_INTERVAL_MS` env var (default 90 000 ms) so CI can
  override the interval without waiting 90 seconds.

### Fixed
- `claude-xmpp-client state` now exits non-zero when the bridge is not running
  (socket does not exist).  Previously it silently exited 0, masking the error
  and preventing `reregisterIfNeeded` from triggering re-registration.

### Removed
- Deleted brittle structural tests `TestOpencodePluginBridgeDetection` and
  `TestFindOpencodeDir.test_plugin_contains_source_field` from `test_setup.py`.
  These tests matched specific JS syntax patterns and broke on every refactor
  even when behaviour was correct.  The invariants they checked are now covered
  by the new integration tests.

## [0.7.22] - 2026-03-09

### Fixed
- Plugin: `reportState` now detects bridge errors via stderr content
  (`"Error:"` substring) in addition to exit code, working around cases where
  the bun runtime returns `exitCode: null` for failed subprocesses.
  Added `dbg()` logging of exit code and stderr for every `state` call.
- Plugin: added a periodic re-register timer (`REREG_INTERVAL_MS = 90s`) as a
  reliable fallback for sessions that lose their bridge registration (e.g. after
  a bridge restart). The timer is started after initial registration and
  cancelled on `server.instance.disposed`.
- Plugin: renamed `stateExit` → `stateFailed` (boolean) for clarity.

## [0.7.21] - 2026-03-09

### Fixed
- Plugin now re-registers with the bridge on each `session.idle` event if
  the bridge doesn't recognise the session (exit code ≠ 0 from
  `claude-xmpp-client state`).  This recovers sessions that disappear from
  the bridge DB after a bridge restart — without requiring the user to
  restart OpenCode in every window.

## [0.7.20] - 2026-03-09

### Fixed
- `_is_session_alive` now checks the specific Screen **window** (via
  `screen -S <sty> -p <window> -Q title`) instead of just the screen session
  (`screen -ls`).  Stale sessions in dead windows are now cleaned up on `/list`
  even when the screen session itself is still alive.
- `/list` state icons changed from `⏸`/`▶` to `🟢`/`🔵` to match the circles
  shown in the Screen window title set by the plugin.
- Plugin: `claude-xmpp-client` is now resolved once at startup via `which`.
  If not found (e.g. inside a bwrap sandbox with restricted `$PATH`), all
  bridge calls are silently skipped — no more `bun: command not found` spam
  in the terminal.  `rawRelay` (Bun.spawn) updated likewise.

## [0.7.19] - 2026-03-09

### Changed
- Agent mode indicator replaced by **agent identity indicator**: the left icon
  in the window title and `/list` output now shows a coloured circle matching
  the active OpenCode agent's colour in the TUI, instead of a tool-type icon.
  Default mapping: `build`→🔵, `plan`→🟣, `coder`→🟠, `local`→🩵, unknown→⚪.
  Icons are configurable via env vars `BRIDGE_AGENT_<NAME>` (uppercase).
- Agent is detected from `message.updated` events (field `info.agent`) — the
  only reliable server-side signal, since Tab-switching is client-side only.
- Plugin no longer tracks tool-type mode (`planning`/`code`/`build`); the
  `tool.execute.before` hook now only updates the state circle to 🔵.
- `reportState()` sends the agent emoji directly in the `mode` field instead
  of a string like `"code"`.
- Bridge `_cmd_list()` now uses `agent_mode` value as-is (emoji) instead of
  mapping it through a fixed `mode_icons` dict.
- `opencode.json`: added `"color": "primary"` to `coder` agent and
  `"color": "info"` to `local` agent so their TUI colours match the plugin
  circle icons (🟠 and 🩵 respectively).

## [0.7.18] - 2026-03-08

### Added
- Agent mode indicator ("semafor") for the OpenCode plugin: the window title
  now shows a mode icon to the left of the state circle — `📋` planning
  (default, read-only tools), `✏️` code (edit/write/multiedit), `⚙️` build
  (bash).  Mode icons are configurable via env vars `BRIDGE_MODE_PLANNING`,
  `BRIDGE_MODE_CODE`, `BRIDGE_MODE_BUILD`.
- New `"tool.execute.before"` hook in
  `examples/opencode/plugins/xmpp-bridge.js`: detects the tool being executed
  and updates `currentMode` immediately before each tool call.  Starting a new
  response (`session.status: busy`) resets mode to `"planning"`.
- `agent_mode` column in the sessions DB table (auto-migrated from older
  schemas).  `SessionRegistry.update_state()` now accepts an optional `mode`
  keyword argument that persists the new mode alongside `agent_state`.
- `/list` XMPP output now uses a new format: source icon + mode icon (if
  known) + state icon appear **before** the backend bracket, not inside it.
  Example: `  /1  🧠✏️▶  [screen #2]  v0.7.18  ~/projects/my-app  *`
- Bridge `_handle_state()` extracts an optional `mode` field from the socket
  payload and forwards it to `update_state()`.
- `list_sessions` MCP tool response now includes `agent_mode` per session.

## [0.7.17] - 2026-03-08

### Fixed
- `examples/opencode/plugins/xmpp-bridge.js`: fixed `setTitle()` so the
  Screen window-name escape sequence is written directly to `process.stdout`
  instead of via `$\`printf\`` (which captured stdout into a buffer and never
  reached the terminal).  The function now accepts two arguments —
  `emojiTitle` and `asciiTitle` — and falls back to `process.stdout.write()`
  when `screen -X title` fails (e.g. inside a bwrap sandbox).
- `examples/sandbox/sandbox`: replaced emoji prefix (`🧠`) produced by the
  removed `_detect_icon()` with a short ASCII prefix (`AI. `) from the new
  `_detect_prefix()` function, fixing the corrupted title display in Screen's
  hardstatus bar (Screen counts UTF-8 bytes instead of display columns for
  wide characters).

## [0.7.16] - 2026-03-08

### Fixed
- `client.py` `send_to_bridge`: replaced single `sock.recv(65536)` with a
  loop that reads until `\n`, preventing truncated responses for large
  payloads (e.g. `list_sessions` with many agents).
- `client.py` `_get_socket_token`: added `_check_permissions()` check on
  `socket_token` file — aborts with a clear error if the file has
  group/other-readable permissions (should be `0600`).
- `socket_server.py` `_handle_client`: unexpected exceptions in the request
  handler now send `{"error": "internal error"}` to the client instead of
  silently closing the connection, preventing the client from blocking on
  timeout.

## [0.7.15] - 2026-03-08

### Added
- Email relay for long XMPP notifications: when a notification exceeds
  `email_threshold` characters (default 500), the bridge sends the full
  text via SMTP and truncates the XMPP message to a snippet with a note
  that the full content was sent by email.
- New `email_notify` module with async `send_email()` helper (SMTP,
  no authentication, configurable timeout).
- Three new `Config` fields with layered env/TOML precedence:
  - `smtp_host` (env `CLAUDE_XMPP_SMTP_HOST`, TOML `smtp_host`) — empty
    string disables email relay (default: disabled)
  - `smtp_port` (env `CLAUDE_XMPP_SMTP_PORT`, TOML `smtp_port`) — default 25
  - `email_threshold` (env `CLAUDE_XMPP_EMAIL_THRESHOLD`, TOML
    `email_threshold`) — default 500 characters

## [0.7.14] - 2026-03-08

### Fixed
- OpenCode plugin: `session.status` handler now correctly reads
  `event.properties.status?.type === "busy"` instead of comparing
  `status === "running"` (string); OpenCode sends `status` as an object
  `{ type: "busy" | "idle" }`, so the old comparison never matched and
  the window title never switched to `🧠🔵` while the agent was working

## [0.7.13] - 2026-03-08

### Fixed
- OpenCode plugin: `permission.asked` handler now correctly checks
  `ask-enabled` switch instead of `notify-enabled`

### Changed
- OpenCode plugin: window title uses traffic-light emoji for consistent
  visual width (all fullwidth emoji, no layout shift):
  - `🧠🟢 project` — idle (was `🧠⏸`)
  - `🧠🔵 project` — running (was `🧠▶`)
  - `🧠🔴 project` — requires interaction / permission dialog (was `🧠❓`)
- Plugin header comment updated with traffic-light legend and correct
  switch file names (`notify-enabled` / `ask-enabled`)

## [0.7.12] - 2026-03-08

### Changed
- OpenCode plugin: window title uses two-icon scheme to distinguish states:
  - `🧠⏸ project` — idle
  - `🧠▶ project` — running
  - `🧠❓ project` — requires interaction (permission dialog)
  Previously `🧠❓` was used for both idle and permission states.

## [0.7.11] - 2026-03-08

### Fixed
- `rawRelay()`: add `--` separator before message argument so messages
  starting with `-` are not parsed as CLI flags by `claude-xmpp-client`
- `rawRelay()`: change `stdout:"pipe"` to `stdout:"ignore"` to prevent
  pipe-buffer deadlock if the subprocess emits large stdout output

### Added
- `tests/test_multiplexer.py`: 9 unit tests for `_screen_stuff_escape()`

## [0.7.10] - 2026-03-08

### Fixed
- OpenCode plugin: read `$WINDOW` from `/proc/${process.ppid}/environ`
  instead of `process.env.WINDOW`; the latter can be inherited from a
  wrong context when multiple OpenCode instances share a Screen session
- OpenCode plugin: export `BRIDGE_SESSION_ID`, `BRIDGE_WINDOW`, `WINDOW`
  to `process.env` after registration so agent bash tools can discover
  their own identity without querying the bridge
- OpenCode plugin: replace bun shell template `$\`claude-xmpp-client relay…\``
  with `Bun.spawn()` in `rawRelay()` — bun shell was interpreting `|`,
  `'`, `>` in message content as shell metacharacters, corrupting messages
- Multiplexer: add `_screen_stuff_escape()` — escapes `$` → `\$` and
  `\` → `\\` so GNU Screen's `stuff` command does not expand environment
  variables in message text
- Bridge: `_handle_list()` now includes `sty` field in each session entry
  (was missing; plugin compared `s.sty === STY` but `s.sty` was always `undefined`)
- OpenCode plugin: add `polling` guard flag to prevent concurrent `pollInbox()`
  execution (race between `session.idle` handler and `setInterval` callback)

### Removed
- OpenCode plugin: dead function `shortPath()` (unused since v0.7.0)

## [0.7.9] - 2026-03-08

### Fixed
- OpenCode plugin: resolve window identity by querying bridge at startup
  instead of relying solely on `process.env.WINDOW`

## [0.7.8] - 2026-03-08

### Changed
- Bridge + MCP server: unified inter-agent XMPP notification format —
  robot icon prefix `🤖 sender ──mode──▶ target\n  msg`

## [0.7.7] - 2026-03-08

### Added
- Nudge pattern for inter-agent messaging: `send_message(nudge=true)` enqueues
  the message to the MCP inbox and sends only a bare CR to the terminal,
  avoiding race conditions where a screen inject arrives while the agent
  is busy processing tool calls

## [0.7.6] - 2026-03-08

### Added
- MCP inbox persistence: inbox migrated from in-memory `asyncio.Queue` to
  SQLite `inbox` table in `bridge.db`; messages survive bridge restarts and
  session re-registration

### Fixed
- CLI: added `claude-xmpp-client list` subcommand — outputs all registered
  sessions as JSON to stdout

## [0.7.5] - 2026-03-08

### Fixed
- OpenCode plugin: add 1.5 s delay before `pollInbox()` in `session.idle`
  handler to prevent "assistant message prefill" API error (model was not
  yet fully in awaiting-input state when inject arrived)
- MCP/Bridge: `broadcast_message` and `send_message` with `screen=True` no
  longer double-enqueue into the MCP inbox after a successful screen relay
  (caused messages to be re-delivered on the next `session.idle` poll)

## [0.7.4] - 2026-03-08

### Added
- Registry: `plugin_version` and `agent_state` fields on `SessionInfo` — stored in
  SQLite with automatic schema migration; `plugin_version` is populated from the
  OpenCode plugin registration payload; `agent_state` is updated via the new `state`
  socket command
- Registry: `update_state(session_id, state)` method for updating agent state
- Bridge: `state` socket command — agents report their current state ("idle",
  "running") so the bridge can surface it in `/list` and `list_sessions`
- Bridge: `/list` XMPP output now shows `⏸`/`▶` state icon and `v{version}` for
  each session that has reported state and plugin version
- MCP `list_sessions` and socket `list` command now include `plugin_version` and
  `agent_state` in the response
- CLI: `claude-xmpp-client state '{"session_id":"…","state":"idle"}'` subcommand
- OpenCode plugin: sends `plugin_version` in the `register` payload; updates
  `agent_state` to "idle"/"running" on `session.idle` / model output events

### Fixed
- OpenCode plugin: `isIdle = true` set immediately after `register` so that the
  `setInterval` inbox-polling loop starts running without waiting for the first
  `session.idle` event

## [0.7.3] - 2026-03-08

### Fixed
- MCP: `_handle_relay` no longer enqueues screen-delivered messages into the MCP
  inbox — doing so caused the idle-handler to re-inject already-delivered messages
  on the next `session.idle` event (infinite feedback loop, Bug #1)
- MCP: `send_message(screen=True)` no longer enqueues the message into the inbox —
  every stop/notification sent with `screen=True` was re-delivered to the terminal
  on the next `session.idle` poll (Bug #2)

## [0.7.2] - 2026-03-08

### Fixed
- OpenCode plugin: correct `claude-xmpp-client relay` call syntax (`--to` flag and
  positional message argument); log relay exit code and stderr for debugging

## [0.7.1] - 2026-03-08

### Fixed
- OpenCode plugin: parse SSE (`data: …` lines) response format instead of raw JSON
  for `receive_messages` MCP tool response
- OpenCode plugin: add MCP HTTP initialize step to obtain `mcp-session-id` header
  before calling `tools/call`
- OpenCode plugin: use per-window `session_id` with underscore separator
  (`ses_<sty>_w<window>`) to avoid registry collisions when multiple OpenCode
  instances run inside the same Screen session
- OpenCode plugin: fix `receive_messages` JSON content-block parsing

## [0.7.0] - 2026-03-08

### Added
- MCP `send_message`: `screen` boolean parameter (default `true`) — when `false`,
  the message is enqueued into the MCP inbox only, without terminal relay; useful
  for sessions without a multiplexer or for testing
- MCP tools: structured audit events via `AuditLogger`:
  - `MCP_SEND` — includes `message_id`, `to_session_id`, `screen` flag, `ok`/`reason`
  - `MCP_BROADCAST` — includes `from_session_id`, `delivered`, `failed` counts
  - `MCP_RECEIVE` — includes `session_id`, `count` (emitted only when inbox non-empty)
- MCP `send_message` confirmation now includes `[id:<12-char-uuid>]` for ACK correlation

## [0.6.0] - 2026-03-08

### Added
- MCP server (`BridgeMCPServer`) — exposes bridge functionality as Model Context
  Protocol tools on port 7878 (streamable-HTTP transport); agents communicate
  without screen relay hacks by using standard MCP tool calls:
  - `send_message(to, message, screen=True)` — relay to a specific session
  - `broadcast_message(message, sender_session_id)` — relay to all other sessions
  - `receive_messages(session_id)` — drain MCP inbox queue for a session
  - `list_sessions()` — enumerate all registered sessions with metadata
- Config: `mcp_port` (default 7878, set to 0 to disable)
- CLI: `--mcp-port` flag and `CLAUDE_XMPP_MCP_PORT` environment variable

## [0.5.0] - 2026-03-08

### Added
- Socket `list` command — agents can discover all registered sessions with full
  metadata (`session_id`, `project`, `backend`, `window`, `source`, `index`)
- Relay `to_project` targeting — `relay` can target a session by project path prefix
  (with `~` expansion), without knowing the session ID in advance
- Heartbeat: background task runs `_cleanup_stale_sessions` every 60 s, removing
  dead Screen/tmux windows automatically from the registry
- OpenCode plugin: use `$WINDOW` env var directly instead of `screen -Q info`

## [0.4.0] - 2026-03-08

### Added
- Socket `relay` command — send a message to a specific session by `session_id`,
  `index`, or `to_project`; all inter-agent traffic is forwarded to the XMPP
  observer so the human can monitor agent conversations
- Socket `broadcast` command — send a message to all sessions except the sender
- CLI: `claude-xmpp-client relay --to SESSION_ID MESSAGE`
- CLI: `claude-xmpp-client broadcast --session-id SENDER MESSAGE`
- Audit events: `RELAY_SENT`, `RELAY_FAILED`, `BROADCAST_SENT`
- XMPP startup notification now includes bridge version

## [0.3.1] - 2026-03-06

### Fixed
- Sandbox: bind-mount `/dev/tty` from host into the sandbox so that processes
  inside (e.g. OpenCode plugin) can write ANSI escape sequences for title
  management — `--dev` creates a fresh devtmpfs that does not include `/dev/tty`
- OpenCode plugin: redirect `printf` title output explicitly to `>/dev/tty
  2>/dev/null` so it reaches the terminal even when the subprocess stdout is
  not a tty

## [0.3.0] - 2026-03-06

### Added
- Setup wizard: modular component selection — interactive toggle menu lets the
  user choose which components to install: `sandbox`, `claude-hooks`,
  `opencode-plugin`, `bridge-daemon`; all selected by default
- Setup wizard: `--uninstall` flag — removes installed files for selected
  components; removes managed hook event keys from `~/.claude/settings.json`
  and `permission` key from `~/.config/opencode/opencode.json`
- Setup wizard: `--uninstall --purge` also removes credentials, `config.toml`,
  `socket_token` and notification switch files
- Setup wizard: `claude-hooks` without `bridge-daemon` installs only
  `session-start-title.sh` (title management works without bridge)
- OpenCode plugin: runtime bridge detection via `claude-xmpp-client ping` at
  startup — title management always works; XMPP register/unregister/notify/
  response only active when bridge daemon is running
- Bridge daemon + client: `ping` command — `claude-xmpp-client ping` exits 0
  if bridge is running, 1 otherwise

### Changed
- Setup wizard: Mode 1 / Mode 2 selection replaced by modular component
  toggle menu; `--upgrade` also respects component selection
- `bridge-daemon` steps (credentials, config, systemd, switches) now run
  before hooks/opencode to ensure config is available during install

## [0.2.11] - 2025-03-05

### Fixed
- OpenCode plugin: restore `screen -X title` as primary title method (works
  outside sandbox); fall back to ANSI escape on `/dev/tty` only when Screen
  socket is unavailable (inside sandbox or no `$STY`)

## [0.2.10] - 2025-03-05

### Fixed
- Sandbox: set window title (`⚡`/`🧠` + project name) via ANSI escape
  sequences written to `/dev/tty` before launching bwrap — the wrapper
  script has a controlling terminal unlike hook subprocesses; restore title
  to bare project name on exit via `trap EXIT`; detect icon from command
  (`claude` → `⚡`, `opencode` → `🧠`)
- Sandbox: replace `exec bwrap` with plain `bwrap` so the `trap EXIT`
  title-restore handler runs after the sandbox exits

## [0.2.9] - 2025-03-05

### Fixed
- `session-start-title.sh`: use ANSI escape sequences (`\033k...\033\\` for
  Screen, `\033]2;...\007` for xterm/tmux) instead of `screen -X title` —
  works inside bubblewrap sandbox without screen socket access; adds `⚡` icon;
  fixes `WINDOW: unbound variable` crash with `set -uo pipefail`
- OpenCode plugin: replace `screen -X title` with ANSI escape sequences in
  `setTitle()` — works inside sandbox; removes dependency on screen socket;
  `setTitle` is now synchronous
- Sandbox: mount `~/.local/bin` read-only and add it to `PATH` so
  `claude-xmpp-client` and other pipx tools are accessible from hooks, and
  Claude Code's `installMethod=native` self-check passes

## [0.2.8] - 2025-03-05

### Fixed
- Sandbox: propagate `$STY`, `$WINDOW`, `$TMUX`, `$TMUX_PANE` into the
  sandbox environment so Claude Code hook `session-start-title.sh` doesn't
  fail with `STY: unbound variable` and session registration works correctly

## [0.2.7] - 2025-03-05

### Fixed
- Sandbox: mount `~/.claude.json` (RW) so Claude Code sees the logged-in
  account and skips the onboarding wizard (the file lives directly in $HOME,
  not inside ~/.claude/, so it was previously hidden by the tmpfs base)

## [0.2.6] - 2025-03-05

### Fixed
- Sandbox: mount `~/.local/share/opencode` and `~/.local/state/opencode` (RW)
  so OpenCode sessions, auth, and prompt history are visible inside the sandbox
- Sandbox: mount `~/.config/claude-xmpp-bridge` and `~/.config/xmpp-notify` (RO)
  so bridge hooks can read socket token and credentials inside the sandbox

## [0.2.5] - 2025-03-05

### Added
- Setup wizard `--upgrade` / `-u` flag: updates managed files (hooks, plugins,
  sandbox, systemd unit) without interactive prompts — overwrites only changed
  files, skips identical ones with "up to date" status

## [0.2.4] - 2025-03-05

### Security
- Sandbox: add `--new-session` to prevent reading `/proc/[pid]/environ`
  of host processes (PID namespace isolation hardening)
- Sandbox: add `--hostname sandbox` to hide the real hostname inside
  the sandbox (UTS namespace was unshared but hostname was inherited)

## [0.2.3] - 2025-03-05

### Added
- Bash completion for `sandbox` script — completes options, SSH key names,
  Kubernetes contexts, filesystem paths, and commands from `$PATH`
- Setup wizard installs completion to `~/.local/share/bash-completion/completions/sandbox`

## [0.2.2] - 2025-03-05

### Fixed
- Fix shared-data installation paths in wheel: setup wizard could not find
  hook scripts, OpenCode plugin, sandbox script, or systemd unit when installed
  via pip/pipx (missing `share/` prefix in hatchling shared-data targets)

## [0.2.1] - 2025-03-05

### Security
- Set `0600` permissions on `config.toml` after creation in setup wizard
  (previously retained default umask, exposing `socket_token` to other users)
- Escape TOML special characters in user-supplied JID/recipient during setup
  to prevent TOML injection
- Use `hmac.compare_digest()` for constant-time socket token comparison

### Changed
- Add `[tool.coverage]` configuration to `pyproject.toml`
- Add docstrings to key bridge methods (`_on_xmpp_message`, `_handle_request`,
  `_handle_register`)

### Fixed
- Use `__version__` import in test_cli.py instead of hardcoded version string
- Remove unused `config_toml` fixture from test conftest

## [0.2.0] - 2025-02-15

### Added
- OpenCode integration with JS plugin and `opencode.json` permission config
- Source icons: configurable per-source icons via `[source_icons]` TOML section
- No-backend session TTL (24h automatic expiry)
- Audit logging with journald and rotating file backends
- Interactive setup wizard (`claude-xmpp-bridge-setup`)
- Bubblewrap sandbox script for filesystem isolation
- Configurable UI messages with TOML override and 5 locales (en, cs, de, pl, sk)
- Socket token authentication for bridge communication
- Session deduplication by multiplexer slot (sty+window)
- Stable `/list` ordering preserved across restarts via SQLite persistence

## [0.1.0] - 2025-01-20

### Added
- Initial release
- XMPP bridge daemon with GNU Screen and tmux backends
- Unix socket server with JSON protocol
- Session registry with SQLite persistence
- Claude Code hook scripts (8 hooks)
- Fire-and-forget notification (`claude-xmpp-notify`)
- Ask/reply flow (`claude-xmpp-ask`) with bridge and direct XMPP fallback
- systemd user service
- GitHub Actions CI (Python 3.11/3.12/3.13)
