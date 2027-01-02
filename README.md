# blood-code

**English** | [中文](README.zh-CN.md)

A personal coding agent CLI written in [Blood](https://github.com/anomalyco/blood). Plain-terminal VT interface — no full-screen TUI.

[![demo](assets/demo.gif)](assets/demo.gif)

## Why it's different

- **One tool: `codemode`** — the model only ever calls a Lua sandbox; inside it a small `tools.*` bridge exposes `read_file`, `write_file`, `edit_file`, `glob_files`, `grep_files`, `run_command`, `web_fetch`. At the protocol level there is exactly one kind of tool call.
- **Streaming Markdown in your terminal** — headings, lists, quotes, box tables with CJK-aware widths, syntax-highlighted code cards, OSC 8 links; tool calls as left-rail cards, thinking as a dim preview; every user message carries a `you #N` locator that survives resume.
- **Sessions that come back** — every frame lands crc32c-sealed in a v2 JSONL log under `~/.blood-code/sessions/v2/<id>/`; `--resume` / `/resume` restore history, images and numbering.
- **Automatic context compaction** — budget-based summarization of old messages; `/compact` on demand.
- **Skills and images** — `/skills` discovers skills from `~/.claude/skills`, `~/.agents/skills` and the workspace `.claude/skills`, `.agents/skills`; Cmd+V / `/paste` / `/image` attach pictures.
- **Follows your terminal theme** — dark / light / plain picked from `NO_COLOR`, `BLOOD_CODE_THEME`, `COLORFGBG` or an OSC 11 probe.

## Quick start

Toolchain: blood **0.0.30** (pinned in `blood-code/workspace.blood`).

```sh
make build                     # build bin/blood-code
bin/blood-code                 # interactive (needs a real terminal)
bin/blood-code "hello"         # one turn
bin/blood-code --resume <id>   # resume into interactive
bin/blood-code --list          # recent sessions
```

The first build downloads the prebuilt `tls.awslc` native archive; for offline builds run `blood pkg fetch` once while online.

## Configuration

`~/.blood-code/settings.json`:

```json
{
  "provider": "myprovider",
  "providers": { "myprovider": { "base_url": "http://127.0.0.1:8080/v1" } },
  "models": { "myprovider": "gpt-5-codex" },
  "auto_compact_percent": 60
}
```

Optional: model metadata such as `context_window`, `reasoning_efforts` level maps, `prompt_suggestions.model` for input-bar ghost suggestions. Field details live in `blood-code/config/main.blood`.

## Common commands

| Command | What it does |
|---|---|
| `/help` | List all commands |
| `/resume [number\|id]` | Switch sessions |
| `/compact` | Compact the context now |
| `/status` | Config, session id, context usage |
| `/skills [name]` | List / activate a skill |
| `/copy` | Write the last reply to a temp `.md` file and copy its path |
| `/editor` | Multi-line input in `$EDITOR` |
| `/quit` | Quit |

Keys: Enter send · Ctrl+J newline · Tab complete / accept suggestion · ESC / Ctrl+C interrupt the turn · Ctrl+D quit.

## Limits

- **Personal use**: no permission gate; the model can run arbitrary commands at your own risk.
- **TLS unaudited**: HTTPS goes through `pkg/http.tls`, not for production.
- **Lua only**: no MCP, no QuickJS, no permission-ask tool.
- **Own sessions only**: resume reads only this project's v2 JSONL, not fx sessions.
- **Blood pre-alpha**: no language/toolchain compatibility guarantees before 1.0.
