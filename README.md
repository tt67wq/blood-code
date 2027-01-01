# blood-code

**English** | [中文](README.zh-CN.md)

A personal coding agent CLI written in [Blood](https://github.com/anomalyco/blood). The design is inspired by fx (a Zig-based coding agent). Interaction is a plain-terminal VT interface (no full-screen TUI).


[![demo](assets/demo.gif)](assets/demo.gif)

## Features

- **codemode**: the only model-facing tool. A Lua sandbox (vendored via FFI) calls 7 built-in tools through the `tools.*` bridge: `read_file` (optional `offset`/`limit` for line reads, returns `next_offset`), `write_file`, `edit_file`, `glob_files`, `grep_files`, `run_command`, `web_fetch`. At the protocol level there is only one kind of tool call.
- **Streaming gateway**: OpenAI chat completions over SSE (`pkg/http` + `http.tls`), incremental streaming output.
- **Session v2 JSONL**: every frame is sealed with crc32c and stored under `~/.blood-code/sessions/v2/<id>/`; `--resume` / `--list` (`--list` shows ID, workspace, mtime, first user message); on exit prints `Continue session with: blood-code --resume <id>`.
- **Context compaction**: automatic compaction based on the settings budget (older messages replaced by a summary); `/compact` triggers it manually.
- **Skills**: `/skills` lists and activates skills discovered in four roots: `~/.claude/skills`, `~/.agents/skills`, and workspace `.claude/skills`, `.agents/skills`.
- **Images**: Cmd+V / `/paste` attaches clipboard images (macOS), `/image <path>` attaches by path; image paths in submitted text are promoted to attachments (`[image #N]`) and restored on resume.
- **Input**: multi-line editing (Ctrl+J / Shift+Enter), `/editor` opens `$EDITOR`, Tab completion, Up/Down history, `/rename` changes the session title (also updates the terminal tab title in Rex).
- **Prompt suggestions**: optional `prompt_suggestions.model`; after a normal reply with an empty input bar, a dim ghost suggestion appears. Tab accepts it into the input bar (not sent until Enter); typing hides it and clearing restores it.
- **Rendering**: streaming Markdown — heading levels, lists, quotes, box tables (CJK-aware widths), fenced code cards with syntax highlighting, OSC 8 hyperlinks; codemode calls render as left-rail cards.
- **Appearance**: 256-color themes dark / light / plain; `NO_COLOR`, `BLOOD_CODE_THEME`, `COLORFGBG`, and an OSC 11 background probe pick the theme automatically.
- **User message locator**: every user message row (including wrapped rows and resumed history) carries a cyan left rail `▌` and an inverted `you #N` chip; OSC 133 A/B prompt marks are emitted for prompt jumping in Rex/Ghostty terminals.
- **Thinking**: reasoning deltas collapse into a dim preview (not persisted), with a braille spinner and elapsed timer while waiting.

## Requirements and build

Toolchain: blood **0.0.30** (pinned by `blood-code/workspace.blood`).

```sh
make build    # build the CLI binary -> bin/blood-code (gitignored)
make test     # full blood test suite
make check    # blood check (types/capabilities)
make lint     # blood lint
```

> The TLS backend (`tls.awslc`) links a prebuilt native archive that is downloaded on the first build. For an offline build or test run, run `blood pkg fetch` once while online (it caches both the package checkouts and the native archives); after that `BLOOD_OFFLINE=1 make build` works from the warm cache.

You can also run without building the binary: `make tui` (VT interactive), `make run MSG="hello"` (single turn), `make resume ID=<id> MSG="hello"`, `make list`.

## Configuration

Config lives under `~/.blood-code/`; settings are read from `~/.blood-code/settings.json` (parsing in `blood-code/config/main.blood`).

| Field | Description |
|---|---|
| `provider` | Active provider name |
| `models.<provider>` | Model name used for that provider |
| `effort` | Top level; default reasoning effort level applied when `--effort` is absent (unmapped = ignored) |
| `providers.<provider>.base_url` | Gateway base URL (requests go to `<base_url>/chat/completions`) |
| `providers.<provider>.auth` | Gateway auth settings |
| `providers.<provider>.model_metadata.<model>.context_window` | Model context window, used for the compaction budget and status line |
| `providers.<provider>.model_metadata.<model>.reasoning_efforts` | `/effort` / `--effort` level-to-wire mapping |
| `auto_compact_tokens` | Top level; compaction threshold in tokens (effective only when >= 50000) |
| `auto_compact_percent` | Top level; compaction threshold as percent of context window (valid range 10–80) |
| `prompt_suggestions.model` | Top level; model for input-bar ghost suggestions (unset or empty = disabled) |

Environment variables:

| Variable | Effect |
|---|---|
| `NO_COLOR` | Non-empty selects the plain theme (no styling) |
| `BLOOD_CODE_THEME` | Explicit `light` / `dark` theme (overrides COLORFGBG / OSC 11 probe) |
| `BLOOD_CODE_COMPACT_BUDGET` | Overrides the compaction budget (tokens; test hook) |
| `BLOOD_CODE_MAX_ROUNDS` | Max model<->sandbox rounds per turn (default 0 = unlimited) |
| `EDITOR` | Editor used by `/editor` (falls back to `vi`) |

## Usage

```sh
blood-code                          # VT interactive mode (default; requires a real terminal)
blood-code --resume <id>            # resume a session into VT interactive (history pre-filled)
blood-code --resume <id> "prompt"   # resume, single turn (streams to stdout)
blood-code "prompt"                 # new session, single turn
blood-code --list                   # list the 20 most recent sessions (id, workspace, mtime, first message)
blood-code --slim <id>              # copy a compacted session’s resumable history to a new ID and keep the original
blood-code --effort <level> ...     # valid in conversation modes; level must be in the model's reasoning_efforts map
blood-code --model <name> ...      # override the model for this run (not written back to settings)
```

Sessions are stored at `~/.blood-code/sessions/v2/<id>/log.jsonl`.

## Interaction and shortcuts

Prompt character: `❯`.

| Key | Action |
|---|---|
| Enter | Send (slash commands only apply on a single line) |
| Ctrl+J / Shift+Enter | Insert a newline at the cursor (multi-line input) |
| Tab | Accept the visible prompt suggestion first; otherwise complete slash command names / `/skills` arguments (repeated Tab cycles candidates) |
| Up / Down | Recall input history (raw path) |
| ESC | Clear input when idle; interrupt the current turn during a turn |
| Ctrl+C | Interrupt the current turn; quit when idle |
| Ctrl+D | Quit (EOF; a pending line is submitted first) |
| Cmd+V | Attach a clipboard image to the pending message list (macOS, kitty keyboard protocol terminals) |
| `q` | Type `q` on an empty prompt to quit |

During a turn, ESC / Ctrl+C only interrupt that turn and return to the prompt; the process does not exit.

In raw mode you can edit a draft while the model is responding or a tool is running. Press Enter to queue text for the next model request in the current turn. The queue is read after the current tool results are complete. If the turn ends or is interrupted first, unsent entries return to the editor above your draft. They do not start another turn automatically.

## Slash commands

| Command | Description |
|---|---|
| `/help` | List available commands |
| `/clear` | Clear the screen |
| `/new` | Start a new session |
| `/reset` | Clear the current conversation context (only the system message remains; the log is kept) |
| `/resume [number\|id]` | List sessions for the current directory numbered, switch in-process by number/id; switch directly with an argument. After switching, the last 20 visible messages of the target session are redrawn |
| `/status`, `/status --source [keyword]` | Show current configuration, session ID, context usage and breakdown; `--source [keyword]` inspects up to eight recent log excerpts covered by the active summary (optional case-sensitive literal search; no messages are sent or restored). (`/context` still works as a hidden alias.) |
| `/effort [level]` | Show or switch the reasoning effort for the current model |
| `/skills [name]` | List skills; pass a name to activate and inject it |
| `/copy` | Write the last assistant reply to a temporary `.md` file and copy its path to the system clipboard (pbcopy/xclip) |
| `/paste` | Attach a clipboard image to the next message |
| `/image <path>` (alias `/img`) | Attach an image by path to the next message |
| `/compact` | Compact the context now |
| `/rename <title>` | Set the session title (also updates the current tab and terminal title in Rex) |
| `/editor` | Open `$EDITOR` for multi-line input (fills the composer, does not submit) |
| `/quit` (alias `/exit`) | Quit |

## Repository layout

```
blood-code/
  README.md  README.zh-CN.md  PLAN.md  PLAN-archive.md  Makefile  fixtures/  assets/(demo.gif)  bin/(gitignored)
  blood-code/            # Blood workspace (workspace.blood pins toolchain + grants)
    cli/                 # entry main / engine / VT interaction vt / resume / prompt / slash / skills
    config/              # settings loading
    gateway/             # SSE chat completions client
    session/             # v2 JSONL session log (crc32c frames / replay)
    compactor/           # context compaction budget and planning
    bridge/              # tools.* bridge inside the codemode sandbox (7 tools)
    lua/                 # vendored Lua FFI host
    vt/                  # plain-terminal VT layer (line editor / Markdown / themes / status)
    spike_http/ spike_tui/  # M0 spike archive
```

`fixtures/` holds behavioral fixtures (SSE samples, tool-turn requests/replies) used by tests.

## Known limitations and red lines

- **Personal use**: no permission gate; the model can run arbitrary commands (full access) at your own risk.
- **Unaudited TLS**: HTTPS uses `pkg/http.tls`; Blood's crypto/TLS is unaudited and not for production.
- **No MCP, no QuickJS**: codemode keeps Lua only; there is no permission-ask tool, clarification happens through reply text.
- **No legacy sessions**: resume only reads this project's own v2 JSONL format.
- **Blood pre-alpha**: no compatibility guarantees for the language or toolchain before 1.0; upgrades are scheduled separately.
